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
    else                             resp = error_obj("not found");

    char *out = cJSON_PrintUnformatted(resp);
    cJSON_Delete(resp);
    cJSON_Delete(req);
    return out;
}
