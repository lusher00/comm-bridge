idf_component_register(
    SRCS "main.c" "can_bus.c" "json_api.c" "usb_link.c" "http_api.c" "serial_ports.c"
         "onboard_spi.c" "ethernet.c" "sdcard.c" "lora.c" "status_led.c"
    INCLUDE_DIRS "."
    REQUIRES esp_driver_twai esp_driver_uart esp_driver_spi esp_driver_gpio esp_driver_sdspi
             esp_driver_usb_serial_jtag esp_timer nvs_flash esp_app_format
             esp_eth esp_netif esp_event esp_http_server fatfs sdmmc)
