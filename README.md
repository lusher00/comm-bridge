# comm-bridge

Multi-protocol bridge and SPI/I2C development board. Wired: CAN,
RS-485, RS-422, RS-232. Network: Ethernet, Wi-Fi, Bluetooth LE, LoRa,
USB. Expansion: mikroBUS socket, Qwiic connector, SPI/I2C header.
Bare-chip ESP32-S3 and SX1262, with both RF sections (matching
networks, PCB antenna, controlled-impedance traces) designed and
measured on this board.

Status: schematic draft 2 (drawn wired, see docs/schematic-A-draft2.pdf and
docs/schematic-review.md for what is still open). Layout not started.

## Layout

- docs/requirements.md   requirements and block-level plan
- docs/stackup.md        stackup, 50 ohm trace geometry, test coupon
- docs/parts.md          part selection and stock status
- docs/pinmap.md         ESP32-S3 pin assignment
- docs/schematic-review.md  what is still open in the schematic
- docs/design-calcs.pdf  design calculation book (22 sheets)
- tools/schgen/          schematic generator (design.py is the design)
- tools/impedance.py     the calculation behind docs/stackup.md
- tools/calcbook/        builds the calculation book (calcs.py holds the numbers)
- hardware/              KiCad project (schematic draft 2)
- firmware/              ESP-IDF project (not created yet)

## Running the impedance script

    python3 -m pip install scipy
    python3 tools/impedance.py
