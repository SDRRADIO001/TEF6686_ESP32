#include "rt880x_open_rf.h"

#ifdef RT880X_OPEN_BOARD
#include <Wire.h>

namespace {
constexpr uint8_t Expander = 0x20;
constexpr uint8_t OutputPort1 = 0x03;
constexpr uint8_t ConfigPort0 = 0x06;
constexpr uint8_t DirectFM = 0x4F;  // RF3: FM, OIRT and direct AIR; mixer off
constexpr uint8_t ExternalAM = 0x2F;  // RF2: external LW/MW/SW antenna via Q5
constexpr uint8_t FerriteMW = 0x5F;   // RF3 plus ME_CTL; mixer off
bool initialized = false;
bool mwFerrite = false;
int applied = -1;

bool WritePort1(uint8_t value) {
  Wire.beginTransmission(Expander);
  Wire.write(OutputPort1);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}
}

bool RT880XOpenInitRF() {
  initialized = false;
  applied = -1;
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

void RT880XOpenSetMWFerrite(bool enabled) { mwFerrite = enabled; }

bool RT880XOpenSelectRF(bool fmInput, bool mwInput) {
  if (!initialized && !RT880XOpenInitRF()) return false;
  const uint8_t desired = fmInput ? DirectFM : mwInput && mwFerrite ? FerriteMW : ExternalAM;
  if (applied == desired) return true;
  if (!WritePort1(desired)) {
    applied = -1;
    return false;
  }
  applied = desired;
  return true;
}
#endif