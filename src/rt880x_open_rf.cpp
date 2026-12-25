#include "rt880x_open_rf.h"

#ifdef RT880X_OPEN_BOARD
#include <Wire.h>
#include <si5351.h>
#include "Tuner_Interface.h"

namespace {
struct BusGuard {
  BusGuard() { Tuner_Lock(); }
  ~BusGuard() { Tuner_Unlock(); }
};
constexpr uint8_t Expander = 0x20;
constexpr uint8_t OutputPort1 = 0x03;
constexpr uint8_t ConfigPort0 = 0x06;
constexpr uint8_t DirectFM = 0x4F;  // RF3: FM, OIRT and direct AIR; mixer off
constexpr uint8_t ExternalAM = 0x2F;  // RF2: external LW/MW/SW antenna via Q5
constexpr uint8_t ExternalAMBypass = 0x0F; // RF1: bypass Q5, retain AM filter.
constexpr uint8_t FerriteMW = 0x5F;   // RF3 plus ME_CTL; mixer off
constexpr uint8_t MixedAir = 0xEF;  // IO1_7 enables AIR_5V via U19; IO1_6/5 select RF4.
Si5351 airClock;
bool clockReady = false;
bool clockMayRun = false;
uint32_t lastCarrier = 0;
bool initialized = false;
bool mwFerrite = false;
bool amPreamp = true;
int applied = -1;

bool WritePort1(uint8_t value) {
  Wire.beginTransmission(Expander);
  Wire.write(OutputPort1);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

// This board uses CLK0 only. Acknowledge and read back the physical enable register.
constexpr uint8_t ClockAddress = 0x60;
int ReadClockRegister(uint8_t reg) {
  Wire.beginTransmission(ClockAddress);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0 || Wire.requestFrom(ClockAddress, uint8_t(1)) != 1) return -1;
  return Wire.read();
}

bool WriteClockRegister(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(ClockAddress);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0 && ReadClockRegister(reg) == value;
}

bool ClockOutput(bool enabled) {
  return WriteClockRegister(3, enabled ? 0xFE : 0xFF);
}
}

bool RT880XOpenInitRF() {
  const BusGuard guard;
  initialized = false;
  applied = -1;
  // The external clock may survive an ESP32-only restart. An absent clock is
  // not a prerequisite failure for ordinary RF3/RF2 reception.
  if (ReadClockRegister(3) >= 0) clockMayRun = !ClockOutput(false);
  if (!WritePort1(DirectFM)) return false;  // Preload with AIR_CTL low before enabling outputs.
  Wire.beginTransmission(Expander);
  Wire.write(ConfigPort0);
  Wire.write(0xFF);
  Wire.write(0x0F);  // Keep the keypad's low twelve bits as inputs.
  initialized = Wire.endTransmission() == 0;
  if (initialized) applied = DirectFM;
  return initialized;
}

bool RT880XOpenMWFerrite() { return mwFerrite; }
bool RT880XOpenMWRouteReady() {
  return applied == (mwFerrite ? FerriteMW : amPreamp ? ExternalAM : ExternalAMBypass);
}

void RT880XOpenSetMWFerrite(bool enabled) { mwFerrite = enabled; }
bool RT880XOpenAMPreamp() { return amPreamp; }
void RT880XOpenSetAMPreamp(bool enabled) { amPreamp = enabled; }

bool RT880XOpenSelectRF(bool fmInput, bool mwInput) {
  const BusGuard guard;
  // Always try to remove RF4 even if a clock-disable transaction was refused.
  if (clockMayRun) {
    if (ClockOutput(false)) clockMayRun = false;
    else log_w("AIR CLK0 disable not acknowledged");
  }
  lastCarrier = 0;
  if (!initialized && !RT880XOpenInitRF()) return false;
  const uint8_t desired = fmInput ? DirectFM : mwInput && mwFerrite ? FerriteMW : amPreamp ? ExternalAM : ExternalAMBypass;
  if (applied == desired) return true;
  if (!WritePort1(desired)) {
    applied = -1;
    return false;
  }
  applied = desired;
  return true;
}

bool RT880XOpenAirMixerEligible(uint32_t carrier100Hz, bool am) {
  return am && carrier100Hz >= 1180000 && carrier100Hz < 1370000;
}

uint32_t RT880XOpenAirCarrier100Hz(unsigned int frequency, int tens) {
  // v300 stores 8.33-kHz channel carriers as +8/+17 kHz; fine input overrides that mapping.
  const unsigned int part = frequency % 25;
  const unsigned int rest = tens >= 0 ? part * 10 + tens / 10 : part == 8 ? 83 : part == 17 ? 167 : part * 10;
  return (frequency - part) * 10UL + rest;
}

bool RT880XOpenMixerActive() { return applied == MixedAir && lastCarrier != 0; }
bool RT880XOpenAirDirectActive() { return applied == DirectFM && !clockMayRun; }
bool RT880XOpenAirClockStopUnconfirmed() { return !RT880XOpenMixerActive() && clockMayRun; }

bool RT880XOpenPrepareMixer(uint32_t carrier100Hz) {
  const BusGuard guard;
  if (!RT880XOpenAirMixerEligible(carrier100Hz, true)) return false;
  if (!initialized && !RT880XOpenInitRF()) return false;
  if (RT880XOpenMixerActive() && lastCarrier == carrier100Hz) return true;
  lastCarrier = 0;
  if (!clockReady) {
    // Wire is already initialized. Refuse a busy/missing chip instead of entering
    // Etherkit init()'s unbounded SYS_INIT wait on the shared receiver bus.
    const int status = ReadClockRegister(0);
    if (status < 0 || (status & 0x80) || !ClockOutput(false) ||
        !WriteClockRegister(183, SI5351_CRYSTAL_LOAD_8PF | 0x12)) return false;
    airClock.clear_bus_error();
    airClock.reset();  // Etherkit constructor already supplies the 25 MHz reference and zero correction.
    airClock.drive_strength(SI5351_CLK0, SI5351_DRIVE_8MA);
    if (airClock.has_bus_error()) return false;
    clockReady = true;
  }
  clockMayRun = true;  // Etherkit can enable CLK0 on its first set_freq().
  airClock.clear_bus_error();
  if (airClock.set_freq((uint64_t(carrier100Hz) + 107000) * 10000ULL, SI5351_CLK0) || airClock.has_bus_error()) {
    clockReady = false;
    log_w("AIR CLK0 programming failed");
    return false;
  }
  bool locked = false;
  for (uint8_t attempt = 0; attempt < 10 && !locked; ++attempt) {
    const int status = ReadClockRegister(0);
    if (status < 0) return false;
    // Si5351A uses XA, not the Si5351C-only CLKIN (bit 4).
    locked = !(status & 0xA8);  // SYS_INIT, LOL_A, LOS_XTAL.
    if (!locked) delay(1);
  }
  if (!locked || !ClockOutput(true)) return false;
  if (applied != MixedAir && !WritePort1(MixedAir)) {
    applied = -1;
    return false;
  }
  applied = MixedAir;
  lastCarrier = carrier100Hz;
  return true;
}
#endif