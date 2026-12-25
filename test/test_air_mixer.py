"""Host test of the board routing and LO command state; no RF hardware is simulated."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class AirMixerTest(unittest.TestCase):
    def test_board_commands(self):
        compiler = os.environ.get('CXX') or shutil.which('g++')
        if not compiler:
            self.skipTest('Set CXX to a host C++ compiler')
        with tempfile.TemporaryDirectory(dir=os.environ.get('MIXER_TEST_TMP')) as folder:
            tmp = Path(folder)
            # Compile the actual board code against minimal bus and clock spies.
            shutil.copy(ROOT / 'src/rt880x_open_rf.cpp', tmp)
            shutil.copy(ROOT / 'src/rt880x_open_rf.h', tmp)
            (tmp / 'Tuner_Interface.h').write_text('inline void Tuner_Lock() {}\ninline void Tuner_Unlock() {}\n')
            (tmp / 'Wire.h').write_text('''#pragma once
#include <stdint.h>
inline void delay(int) {}
#define log_w(...) ((void)0)
struct Bus {
  int address, reg, value, count, status = 0, clock = 0, route = -1;
  bool missing = false, failRoute = false, failDisable = false;
  void beginTransmission(int a) { address = a; count = 0; }
  void write(int n) { if (count++ == 0) reg = n; else if (count == 2) value = n; }
  int endTransmission(bool = true) {
    if (address == 0x60 && missing) return 2;
    if (address == 0x20 && reg == 3) {
      if (failRoute) return 2;
      route = value;
    }
    if (address == 0x60 && count > 1) {
      if (reg == 3 && value == 255 && failDisable) return 2;
      if (reg == 3) clock = value;
    }
    return 0;
  }
  int requestFrom(int, int) { return 1; }
  int read() { return reg == 0 ? status : reg == 3 ? clock : 0x92; }
};
extern Bus Wire;
''')
            (tmp / 'si5351.h').write_text('''#pragma once
#include "Wire.h"
constexpr int SI5351_CRYSTAL_LOAD_8PF=0x80, SI5351_CLK0=0, SI5351_DRIVE_8MA=3;
extern uint64_t lo;
extern bool failSet;
struct Si5351 {
  bool busError = false;
  void clear_bus_error() { busError = false; }
  bool has_bus_error() const { return busError; }
  void reset() {}
  void drive_strength(int, int) {}
  int set_freq(uint64_t f, int) { if (failSet) busError = true; else lo = f; return 0; }
};
''')
            (tmp / 'check.cpp').write_text('''#include <cassert>
#include "Wire.h"
#include "rt880x_open_rf.h"
Bus Wire;
uint64_t lo;
bool failSet;
int main() {
  assert(RT880XOpenInitRF() && Wire.route == 0x4f && Wire.clock == 255);
  assert(RT880XOpenAirDirectActive());
  assert(!RT880XOpenAirMixerEligible(1179999, true));
  assert(RT880XOpenAirMixerEligible(1180000, true));
  assert(RT880XOpenAirMixerEligible(1369999, true));
  assert(!RT880XOpenAirMixerEligible(1370000, true));
  assert(!RT880XOpenAirMixerEligible(1250000, false));
  assert(RT880XOpenAirCarrier100Hz(118008, -1) == 1180083);
  assert(RT880XOpenAirCarrier100Hz(118017, -1) == 1180167);
  assert(RT880XOpenAirCarrier100Hz(118016, 70) == 1180167);
  Wire.missing = true;
  assert(!RT880XOpenPrepareMixer(1180000) && RT880XOpenAirDirectActive());
  Wire.missing = false;
  const int clockFaults[] = {0x80, 0x20, 0x08};
  for (int fault : clockFaults) {  // SYS_INIT, PLLA unlock, XA reference loss
    Wire.status = fault;
    assert(!RT880XOpenPrepareMixer(1180000) && !RT880XOpenMixerActive());
    assert(RT880XOpenSelectRF(true) && RT880XOpenAirDirectActive());
  }
  Wire.status = 0x10;  // Si5351A does not use the Si5351C-only CLKIN input.
  assert(RT880XOpenPrepareMixer(1180083) && RT880XOpenMixerActive());
  Wire.status = 0;
  assert(Wire.route == 0xef && Wire.clock == 254 && lo == 12870830000ULL);
  assert(RT880XOpenPrepareMixer(1369750) && lo == 14767500000ULL);
  Wire.failDisable = true;
  assert(RT880XOpenSelectRF(true) && Wire.route == 0x4f && !RT880XOpenAirDirectActive());
  assert(RT880XOpenAirClockStopUnconfirmed());
  Wire.failDisable = false;
  assert(RT880XOpenSelectRF(true) && Wire.clock == 255 && RT880XOpenAirDirectActive());
  assert(!RT880XOpenAirClockStopUnconfirmed());
  Wire.failRoute = true;
  assert(!RT880XOpenPrepareMixer(1250000) && !RT880XOpenMixerActive());
  Wire.failRoute = false;
  assert(RT880XOpenSelectRF(true) && RT880XOpenAirDirectActive());
  assert(RT880XOpenPrepareMixer(1250000) && RT880XOpenMixerActive());
  failSet = true;
  assert(!RT880XOpenPrepareMixer(1250025) && !RT880XOpenMixerActive());
  assert(RT880XOpenSelectRF(false) && Wire.route == 0x2f && Wire.clock == 255);
  RT880XOpenSetMWFerrite(true);
  assert(RT880XOpenSelectRF(false, true) && Wire.route == 0x5f);
  assert(RT880XOpenAMPreamp());
  RT880XOpenSetAMPreamp(false);
  RT880XOpenSetMWFerrite(false);
  assert(RT880XOpenSelectRF(false, true) && Wire.route == 0x0f && RT880XOpenMWRouteReady());
  RT880XOpenSetMWFerrite(true);
  assert(!RT880XOpenMWRouteReady());
  assert(RT880XOpenSelectRF(false, true) && Wire.route == 0x5f && RT880XOpenMWRouteReady());
  assert(RT880XOpenSelectRF(true) && Wire.route == 0x4f && !RT880XOpenMWRouteReady());
  failSet = false;
  assert(RT880XOpenPrepareMixer(1250000) && Wire.route == 0xef);
  assert(RT880XOpenSelectRF(false) && Wire.route == 0x0f);
  RT880XOpenSetAMPreamp(true);
  assert(RT880XOpenSelectRF(false) && Wire.route == 0x2f);
}
''')
            exe = tmp / 'check.exe'
            env = os.environ.copy()
            env['PATH'] = str(Path(compiler).parent) + os.pathsep + env['PATH']
            subprocess.run([compiler, '-std=c++17', '-Wall', '-Wextra', '-Werror', '-DRT880X_OPEN_BOARD', '-I', str(tmp),
                            str(tmp / 'rt880x_open_rf.cpp'), str(tmp / 'check.cpp'), '-o', str(exe)], env=env, check=True)
            subprocess.run([str(exe)], env=env, check=True)


if __name__ == '__main__':
    unittest.main()
