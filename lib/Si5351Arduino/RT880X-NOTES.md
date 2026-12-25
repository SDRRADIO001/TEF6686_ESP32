# Etherkit Si5351 for RT-880X Open

Based on Etherkit Si5351Arduino 2.2.0, upstream commit
`845902715f88d54107e5248500f082800047cabe` (v2.2.0). The upstream driver
sources match the Si5351 driver used by the RT-880X V16 shipping firmware,
apart from line endings. The GPLv3 license is in `licence.txt`.

RT-880X Open changes (2026-12-25): retain a sticky I2C error across
the driver's reads and writes so the receiver can reject an unsuccessful
PLL/CLK0 programming sequence. Also match array allocations with `delete[]`.
Frequency calculation is unchanged.