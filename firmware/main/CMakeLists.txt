idf_component_register(
    SRCS "main.c" "can_bus.c" "json_api.c" "usb_link.c" "serial_ports.c"
         "onboard_spi.c" "status_led.c"
    INCLUDE_DIRS "."
    REQUIRES esp_driver_twai esp_driver_uart esp_driver_spi esp_driver_gpio
             esp_driver_usb_serial_jtag esp_timer nvs_flash esp_app_format)
