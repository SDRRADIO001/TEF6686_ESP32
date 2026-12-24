#pragma once

#ifdef RT880X_OPEN_BOARD
bool RT880XOpenInitRF();
bool RT880XOpenSelectRF(bool fmInput, bool mwInput = false);
bool RT880XOpenMWFerrite();
void RT880XOpenSetMWFerrite(bool enabled);
#endif