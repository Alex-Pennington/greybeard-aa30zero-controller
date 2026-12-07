# Source register

S1: RigExpert, AA-30.ZERO specifications and discontinued-product listing, accessed 2026-12-03: https://rigexpert.com/kits/aa-30-zero/ and https://rigexpert.com/discontinued-products/rigexpert-aa-30-zero/ . Published ranges, RF output and supply, form factor. No safe external RF input rating established from these pages.

S2: RigExpert, Getting started with .ZERO (2017 bridge example), accessed 2026-12-03: https://rigexpert.com/news/getting-started-with-zero/ ; alternate manufacturer page https://old.rigexpert.com/products/antenna-analyzers/aa-30-zero/getting-started-with-the-zero/ . UART pin mapping, Arduino Uno passthrough example, ASCII protocol. Manufacturer sample uses differing host baud examples and FRX10 returns eleven rows despite table wording. No copied firmware or third-party source code included. Actual installed firmware and settings unverified.

O1: Owner reports analyzer already attached to Arduino Uno running serial passthrough. No image, source file or measured configuration supplied. Preserve installation.

Companion repo references: https://github.com/Alex-Pennington/greybeard-sg500-controller ; https://github.com/Alex-Pennington/greybeard-sg235-controller ; https://github.com/Alex-Pennington/greybeard-atauto-controller . No changes authorized by this baseline. No measured values or calibration results implied.

> *Superseded 2026-12-07, O1: a flash readback showed that the Uno held a load-cell calibration
> program with HX711 strings, not a serial passthrough. O1 did not describe the installed
> firmware. By Alex's ruling, the Uno now runs RigExpert's stock repeater [R1] (BENCH_RECORD
> BR-2026-12-07-02; DECISIONS "D01 update", "D01/D02/D03 update").*

## Sources added 2026-12-07

The full register of the capability survey, 36 sources, is in
[CAPABILITY_SURVEY.md](CAPABILITY_SURVEY.md), "References". The sources the repo leans on most are
listed here. Archive URLs are given where the live site refuses automated fetches.

[R1] RigExpert Ukraine Ltd., *AA-30.ZERO*, GitHub repository RigExpertDev/AA-30.ZERO, commit
e3ae122. Licence: none declared. https://github.com/RigExpertDev/AA-30.ZERO. Source of the
`AA-30_ZERO_serial_repeater.ino` sketch now on the Uno. It is cited, not copied, because it
carries no licence.

[R2] RigExpert, "Data exchange with RigExpert antenna analyzers," web page. [Online]. Available:
https://web.archive.org/web/20231110102732/https://old.rigexpert.com/data-exchange-with-rigexpert-antenna-analyzers/
(the family command set, including `ON`, `OFF` and the `FLASH*` commands; CAPABILITY_SURVEY [1]).

[R3] A. Antonov, "New firmware for AA-30 ZERO," RigExpert blog. [Online]. Available:
https://web.archive.org/web/20260207170909/https://old.rigexpert.com/new-firmware-for-aa-30-zero/
(firmware 2.0, and "Don't use Arduino" for updates; CAPABILITY_SURVEY [2]).

[R4] RigExpert, "Getting started with the ZERO," product page. [Online]. Available:
https://web.archive.org/web/20260716105137/https://old.rigexpert.com/products/antenna-analyzers/aa-30-zero/getting-started-with-the-zero/
(UART pins, the Uno bridge, the `FRX10` example; S2 above; CAPABILITY_SURVEY [3]).

[R5] RigExpert, "AA-30.ZERO specifications," product page. [Online]. Available:
https://web.archive.org/web/20250822222953/https://old.rigexpert.com/products/antenna-analyzers/aa-30-zero/specifications-zero/
(CAPABILITY_SURVEY [5]).

[R6] RigExpert, "AA-30 ZERO schematics and drawings," schematic. [Online]. Available:
https://web.archive.org/web/20220324193931/https://www.rigexpert.com/files/manuals/aa30zero/AA-30_ZERO_schematics_and_drawings.pdf
(CAPABILITY_SURVEY [6]).

[R7] Rig Expert Ukraine Ltd., "AA-30 / AA-54 Antenna Analyzer User's manual." [Online]. Available:
https://web.archive.org/web/20241204022659/https://rigexpert.com/files/product_documentation/aa3054/aa-30-54-manual.pdf
(RF input warnings; CAPABILITY_SURVEY [7]).

[R8] RigExpert, "Index of /files/firmware/aa30zero/rev_1," file listing. [Online]. Available:
https://web.archive.org/web/20201112032248/https://rigexpert.com/files/firmware/aa30zero/rev_1/
(published firmware 1.5 to 1.9; CAPABILITY_SURVEY [8]).

[R9] Rig Expert Ukraine Ltd., *AntScope2*, GitHub repository rigexpert/AntScope2, commit 72f6bab.
Licence: GNU GPL version 3. https://github.com/rigexpert/AntScope2 (the `BOOTLOADER` update path
and `off` on stop; CAPABILITY_SURVEY [18]).

[R10] Silicon Laboratories, "Si5351A/B/C-B I2C-Programmable Any-Frequency CMOS Clock Generator +
VCXO," datasheet, Rev. 1.3. [Online]. Available:
https://cdn.sparkfun.com/assets/3/e/a/9/a/Si5351-datasheet.pdf (the RF source; CAPABILITY_SURVEY [15]).
