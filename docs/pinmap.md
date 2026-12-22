# comm-bridge: ESP32-S3FN8 pin map (rev A draft 1)

39 usable GPIO. 36 assigned, 3 spare (all strapping pins).

| GPIO | Chip pin | Net          | Function                         | Note |
|------|----------|--------------|----------------------------------|------|
| 0    | 5        | BOOT         | Boot button                      | Strapping pin |
| 1    | 6        | MB_AN        | mikroBUS AN                      | ADC1 |
| 2    | 7        | MB_PWM       | mikroBUS PWM                     | |
| 3    | 8        | GPIO3_SPARE  | Spare, test pad                  | Strapping pin |
| 4    | 9        | MB_INT       | mikroBUS INT                     | |
| 5    | 10       | MB_RST       | mikroBUS RST                     | |
| 6    | 11       | MB_CS        | mikroBUS CS                      | |
| 7    | 12       | EXP_SCK      | Expansion SPI clock              | |
| 8    | 13       | EXP_MOSI     | Expansion SPI MOSI               | |
| 9    | 14       | EXP_MISO     | Expansion SPI MISO               | |
| 10   | 15       | EXP_CS2      | Header chip select               | |
| 11   | 16       | SPI_MOSI     | On-board SPI MOSI                | Native SPI2 pin |
| 12   | 17       | SPI_SCK      | On-board SPI clock               | Native SPI2 pin |
| 13   | 18       | SPI_MISO     | On-board SPI MISO                | Native SPI2 pin |
| 14   | 19       | ETH_CS       | W5500 chip select                | |
| 15   | 21       | ETH_INT      | W5500 interrupt                  | |
| 16   | 22       | SD_CS        | microSD chip select              | |
| 17   | 23       | I2C_SDA      | I2C data                         | mikroBUS, Qwiic, header |
| 18   | 24       | I2C_SCL      | I2C clock                        | |
| 19   | 25       | USB_DN       | USB D-                           | |
| 20   | 26       | USB_DP       | USB D+                           | |
| 21   | 27       | LED_DIN      | Status LED data                  | Through 5 V buffer |
| 26   | 28       | EXP_IO       | Header GPIO                      | |
| 33   | 38       | LORA_NSS     | SX1262 chip select               | |
| 34   | 39       | LORA_BUSY    | SX1262 BUSY                      | |
| 35   | 40       | LORA_DIO1    | SX1262 interrupt                 | |
| 36   | 41       | LORA_NRST    | SX1262 reset                     | |
| 37   | 42       | CAN_TX       | CAN transmit                     | |
| 38   | 43       | CAN_RX       | CAN receive                      | |
| 39   | 44       | RS485_TX     | RS-485 transmit                  | JTAG pin, JTAG is on USB |
| 40   | 45       | RS485_RX     | RS-485 receive                   | |
| 41   | 47       | RS485_DE     | RS-485 driver enable             | Pulled low |
| 42   | 48       | MB_TX        | mikroBUS UART TX                 | |
| 43   | 49       | RS232_TX     | RS-232 transmit, U0TXD pogo pad  | Boot ROM prints here at reset |
| 44   | 50       | RS232_RX     | RS-232 receive, U0RXD pogo pad   | 1 k from the transceiver |
| 45   | 51       | GPIO45_SPARE | Spare, test pad                  | Strapping pin |
| 46   | 52       | GPIO46_SPARE | Spare, test pad                  | Strapping pin |
| 47   | 37       | MB_RX        | mikroBUS UART RX                 | |
| 48   | 36       | LED2_IO48    | Status LED 2 (D203, yellow)      | High = on. Also on header pin 12 |

GPIO27 to GPIO32 (chip pins 30 to 35) belong to the in-package flash
and are not connected.
