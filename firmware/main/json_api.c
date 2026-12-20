// The bridge's JSON interface. Transport-independent: one request object in,
// one response object out. The CAN commands carry the same bodies as canweb's
// HTTP API, so an HTTP server added later maps one-to-one:
//
//   {"cmd":"bus"}                                  GET  /api/bus
//   {"cmd":"send","id":"123","data":"01 02","ext":false}   POST /api/send
//   {"cmd":"clear"}                                POST /api/clear
//   {"cmd":"log","limit":500}                      GET  /api/log?limit=500
//   {"cmd":"info"}                                 bridge only
//
// Bridge commands (no canweb equivalent):
//   {"cmd":"status"}                               every port at once
//   {"cmd":"eth"}  {"cmd":"sd"}  {"cmd":"lora"}    one port's status
//   {"cmd":"sdlog","on":true}                      CAN frames to /sdcard/canlogNNN.csv
//   {"cmd":"lora_send","data":"01 02"} or {"cmd":"lora_send","text":"hi"}
//   {"cmd":"lora_rx"}                              packets received since last call
//   {"cmd":"lora_config","sf":9,"bw_khz":125,"cr":5,"power_dbm":14,"freq_hz":915000000}
//   {"cmd":"serial_write","port":"rs485","data":"01 03 00 00 00 01 84 0a"}
//   {"cmd":"serial_read","port":"rs232","max":256,"timeout_ms":100}
//
// Errors come back as {"error":"..."}, as canweb does.
#include <ctype.h>
#include <stdlib.h>
#include <string.h>
#include "ports.h"
#include "esp_app_desc.h"

static cJSON *error_obj(const char *msg)
{
    cJSON *o = cJSON_CreateObject();
    cJSON_AddStringToObject(o, "error", msg);
    return o;
}

static cJSON *ok_obj(void)
{
    cJSON *o = cJSON_CreateObject();
    cJSON_AddTrueToObject(o, "ok");
    return o;
}

// "01 02 ff" or "0102ff" -> bytes. Returns length, or -1 if malformed/too long.
static int parse_hex(const char *s, uint8_t *out, int max)
{
    int n = 0, nib = -1;
    for (; *s; s++) {
        if (isspace((unsigned char)*s)) continue;
        if (!isxdigit((unsigned char)*s)) return -1;
        int v = isdigit((unsigned char)*s) ? *s - '0' : (tolower((unsigned char)*s) - 'a' + 10);
        if (nib < 0) { nib = v; continue; }
        if (n >= max) return -1;
        out[n++] = (uint8_t)(nib << 4 | v);
        nib = -1;
    }
    return nib < 0 ? n : -1;
}

static cJSON *cmd_send(const cJSON *req)
{
    // canweb: arb = int(str(b["id"]), 16), so "id" is hex whether sent as a string or a number
    const cJSON *jid = cJSON_GetObjectItem(req, "id");
    char idbuf[16];
    const char *ids = NULL;
    if (cJSON_IsString(jid)) ids = jid->valuestring;
    else if (cJSON_IsNumber(jid)) { snprintf(idbuf, sizeof idbuf, "%d", jid->valueint); ids = idbuf; }
    if (!ids) return error_obj("'id'");
    char *end;
    unsigned long id = strtoul(ids, &end, 16);
    if (end == ids || *end || id > 0x1FFFFFFF) return error_obj("bad id");

    uint8_t data[8];
    const cJSON *jdata = cJSON_GetObjectItem(req, "data");
    int len = parse_hex(cJSON_IsString(jdata) ? jdata->valuestring : "", data, sizeof data);
    if (len < 0) return error_obj("bad data");

    const cJSON *jext = cJSON_GetObjectItem(req, "ext");
    bool ext = cJSON_IsBool(jext) ? cJSON_IsTrue(jext) : id > 0x7FF;
    if (!ext && id > 0x7FF) return error_obj("bad id");

    esp_err_t err = can_bus_send(id, data, len, ext);
    return err == ESP_OK ? ok_obj() : error_obj(esp_err_to_name(err));
}

static void to_hex(const uint8_t *d, int n, char *out)   // "01 02 ff"
{
    static const char H[] = "0123456789abcdef";
    char *p = out;
    for (int i = 0; i < n; i++) { if (i) *p++ = ' '; *p++ = H[d[i] >> 4]; *p++ = H[d[i] & 15]; }
    *p = 0;
}

static int get_int(const cJSON *req, const char *key, int dflt)
{
    const cJSON *v = cJSON_GetObjectItem(req, key);
    return cJSON_IsNumber(v) ? v->valueint : dflt;
}

// "data" as hex, or "text" as raw characters. Returns length or -1.
static int get_payload(const cJSON *req, uint8_t *out, int max)
{
    const cJSON *t = cJSON_GetObjectItem(req, "text");
    if (cJSON_IsString(t)) {
        int n = strlen(t->valuestring);
        if (n > max) return -1;
        memcpy(out, t->valuestring, n);
        return n;
    }
    const cJSON *d = cJSON_GetObjectItem(req, "data");
    return parse_hex(cJSON_IsString(d) ? d->valuestring : "", out, max);
}

static cJSON *result(esp_err_t err) { return err == ESP_OK ? ok_obj() : error_obj(esp_err_to_name(err)); }

static cJSON *cmd_lora_send(const cJSON *req)
{
    uint8_t buf[255];
    int n = get_payload(req, buf, sizeof buf);
    if (n <= 0) return error_obj("bad data");
    return result(lora_send(buf, n));
}

static cJSON *cmd_lora_rx(void)
{
    // Heap, not static: USB and HTTP requests can run this at the same time.
    lora_packet_t *p = malloc(4 * sizeof *p);
    char *hex = malloc(3 * 255 + 1);
    if (!p || !hex) { free(p); free(hex); return error_obj("no memory"); }
    cJSON *arr = cJSON_CreateArray();
    int n;
    while ((n = lora_receive(p, 4)) > 0) {
        for (int i = 0; i < n; i++) {
            cJSON *o = cJSON_CreateObject();
            to_hex(p[i].data, p[i].len, hex);
            cJSON_AddStringToObject(o, "data", hex);
            cJSON_AddNumberToObject(o, "rssi", p[i].rssi);
            cJSON_AddNumberToObject(o, "snr", p[i].snr);
            cJSON_AddItemToArray(arr, o);
        }
    }
    free(p);
    free(hex);
    return arr;
}

static cJSON *cmd_lora_config(const cJSON *req)
{
    cJSON *st = lora_status();
    lora_config_t c = {
        .freq_hz   = get_int(req, "freq_hz",   cJSON_GetObjectItem(st, "freq_hz")->valueint),
        .sf        = get_int(req, "sf",        cJSON_GetObjectItem(st, "sf")->valueint),
        .bw_khz    = get_int(req, "bw_khz",    cJSON_GetObjectItem(st, "bw_khz")->valueint),
        .cr        = get_int(req, "cr",        cJSON_GetObjectItem(st, "cr")->valueint),
        .power_dbm = get_int(req, "power_dbm", cJSON_GetObjectItem(st, "power_dbm")->valueint),
    };
    cJSON_Delete(st);
    return result(lora_configure(&c));
}

static int port_of(const cJSON *req)   // 0 = rs485, 1 = rs232, -1 = bad
{
    const cJSON *p = cJSON_GetObjectItem(req, "port");
    if (!cJSON_IsString(p)) return -1;
    if (!strcmp(p->valuestring, "rs485") || !strcmp(p->valuestring, "rs422")) return 0;
    if (!strcmp(p->valuestring, "rs232")) return 1;
    return -1;
}

static cJSON *cmd_serial_write(const cJSON *req)
{
    uint8_t buf[512];
    int port = port_of(req), n = get_payload(req, buf, sizeof buf);
    if (port < 0) return error_obj("bad port");
    if (n < 0) return error_obj("bad data");
    int w = port == 0 ? rs485_write(buf, n) : rs232_write(buf, n);
    if (w < 0) return error_obj("write failed");
    cJSON *o = ok_obj();
    cJSON_AddNumberToObject(o, "written", w);
    return o;
}

static cJSON *cmd_serial_read(const cJSON *req)
{
    uint8_t buf[256];
    char hex[3 * 256 + 1];
    int port = port_of(req);
    if (port < 0) return error_obj("bad port");
    int max = get_int(req, "max", 256), ms = get_int(req, "timeout_ms", 100);
    if (max < 1 || max > 256) max = 256;
    if (ms < 0 || ms > 5000) ms = 5000;
    int n = port == 0 ? rs485_read(buf, max, ms) : rs232_read(buf, max, ms);
    if (n < 0) return error_obj("read failed");
    to_hex(buf, n, hex);
    cJSON *o = cJSON_CreateObject();
    cJSON_AddStringToObject(o, "data", hex);
    return o;
}

static cJSON *cmd_info(void)
{
    const esp_app_desc_t *app = esp_app_get_description();
    cJSON *o = cJSON_CreateObject();
    cJSON_AddStringToObject(o, "name", app->project_name);
    cJSON_AddStringToObject(o, "version", app->version);
    cJSON_AddStringToObject(o, "board", "comm-bridge rev A");
    return o;
}

char *json_api_handle(const char *request)
{
    cJSON *req = cJSON_Parse(request), *resp;
    const cJSON *cmd = cJSON_GetObjectItem(req, "cmd");
    const char *c = cJSON_IsString(cmd) ? cmd->valuestring : "";

    if (!cJSON_IsObject(req))        resp = error_obj("not a JSON object");
    else if (!strcmp(c, "bus"))      resp = can_bus_snapshot();
    else if (!strcmp(c, "send"))     resp = cmd_send(req);
    else if (!strcmp(c, "clear"))  { can_bus_clear_stats(); resp = ok_obj(); }
    else if (!strcmp(c, "log")) {
        const cJSON *lim = cJSON_GetObjectItem(req, "limit");
        resp = can_bus_log_rows(cJSON_IsNumber(lim) ? lim->valueint : 500);
    }
    else if (!strcmp(c, "info"))     resp = cmd_info();
    else if (!strcmp(c, "eth"))      resp = eth_status();
    else if (!strcmp(c, "sd"))       resp = sdcard_status();
    else if (!strcmp(c, "lora"))     resp = lora_status();
    else if (!strcmp(c, "status")) {
        resp = cmd_info();
        cJSON_AddItemToObject(resp, "eth", eth_status());
        cJSON_AddItemToObject(resp, "sd", sdcard_status());
        cJSON_AddItemToObject(resp, "lora", lora_status());
    }
    else if (!strcmp(c, "sdlog")) {
        const cJSON *on = cJSON_GetObjectItem(req, "on");
        if (cJSON_IsFalse(on)) { sdlog_stop(); resp = sdcard_status(); }
        else {
            esp_err_t e = sdlog_start();
            resp = e == ESP_OK ? sdcard_status() : error_obj(e == ESP_ERR_INVALID_STATE ? "no card" : esp_err_to_name(e));
        }
    }
    else if (!strcmp(c, "lora_send"))    resp = cmd_lora_send(req);
    else if (!strcmp(c, "lora_rx"))      resp = cmd_lora_rx();
    else if (!strcmp(c, "lora_config"))  resp = cmd_lora_config(req);
    else if (!strcmp(c, "serial_write")) resp = cmd_serial_write(req);
    else if (!strcmp(c, "serial_read"))  resp = cmd_serial_read(req);
    else                             resp = error_obj("not found");

    char *out = cJSON_PrintUnformatted(resp);
    cJSON_Delete(resp);
    cJSON_Delete(req);
    return out;
}
