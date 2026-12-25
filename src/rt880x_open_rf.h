#pragma once

#ifdef RT880X_OPEN_BOARD
#include <stdint.h>
bool RT880XOpenInitRF();
bool RT880XOpenSelectRF(bool fmInput, bool mwInput = false);
bool RT880XOpenMWFerrite();
bool RT880XOpenMWRouteReady();
void RT880XOpenSetMWFerrite(bool enabled);
bool RT880XOpenAMPreamp();
void RT880XOpenSetAMPreamp(bool enabled);
bool RT880XOpenAirMixerEligible(uint32_t carrier100Hz, bool am);
uint32_t RT880XOpenAirCarrier100Hz(unsigned int frequency, int tens);
bool RT880XOpenPrepareMixer(uint32_t carrier100Hz);
bool RT880XOpenMixerActive();
bool RT880XOpenAirDirectActive();
bool RT880XOpenAirClockStopUnconfirmed();
#endif