# comm-bridge firmware

ESP-IDF 6.1 project for the rev A board (ESP32-S3FN8). Pin map in
`main/board.h`, copied from `docs/pinmap.md`.

## Build and flash

Open `comm-bridge-firmware.code-workspace` in VS Code and run the
`idf: build` or `idf: flash + monitor` task, or from a shell:

    . ~/.espressif/tools/activate_idf_v6.1.1.sh
    idf.py build flash monitor

At start the status LED is amber, then green if every port answered or
blue if something is missing. The log lists each init step's result.

## What runs

| Port     | File            | State |
|----------|-----------------|-------|
| CAN      | can_bus.c       | TWAI, 250 kbit/s, per-ID stats and frame log |
| USB      | usb_link.c      | JSON lines on USB Serial/JTAG (console shares it) |
| Ethernet | ethernet.c      | W5500, DHCP, MAC from eFuse |
| HTTP     | http_api.c      | canweb routes on port 8090, every interface |
| microSD  | sdcard.c        | FAT at /sdcard, CAN log as canweb CSV |
| LoRa     | lora.c          | SX1262, 915 MHz, SF7/125 kHz/CR 4/5, +22 dBm |
| RS-485   | serial_ports.c  | UART1, DE driven by the UART in half-duplex mode |
| RS-232   | serial_ports.c  | UART0 (the boot ROM also prints here at reset) |
| LED      | status_led.c    | WS2812B |

Not written yet: Wi-Fi and BLE provisioning, gs_usb, the TCP CAN socket,
MQTT, Modbus RTU, SPI/I2C transaction commands, OTA.

## JSON interface

The same commands work over USB (one object per line) and HTTP
(`POST /api` with the object as the body). The CAN commands match
canweb's HTTP API, so `GET /api/bus`, `POST /api/send`,
`POST /api/clear` and `GET /api/log?limit=N` also work as canweb routes.

    {"cmd":"bus"}
    {"cmd":"send","id":"123","data":"01 02","ext":false}
    {"cmd":"clear"}
    {"cmd":"log","limit":500}
    {"cmd":"info"}  {"cmd":"status"}  {"cmd":"eth"}  {"cmd":"sd"}  {"cmd":"lora"}
    {"cmd":"sdlog","on":true}
    {"cmd":"lora_send","text":"hello"}
    {"cmd":"lora_rx"}
    {"cmd":"lora_config","sf":9,"power_dbm":14}
    {"cmd":"serial_write","port":"rs485","data":"01 03 00 00 00 01 84 0a"}
    {"cmd":"serial_read","port":"rs485","max":256,"timeout_ms":100}

Errors come back as `{"error":"..."}`.

## Bring-up notes

- SX1262: the TCXO is always powered, so the driver never enables DIO3
  TCXO control. DIO2 drives the RF switch. Frequency is limited to
  902 to 928 MHz because the matching network is built for that band.
- W5500, SX1262 and the SD card share SPI2. Some SD cards do not release
  MISO until they are initialised; if Ethernet or LoRa fail only with a
  card inserted, that is the first thing to check.
- Nothing here has run on hardware yet. Every driver is compile-tested only.
