// Modelo de include/secrets.h. O arquivo real é gerado por `uv run tools/dev_setup.py`
// (com a CA e a senha MQTT do ambiente local) e nunca é versionado.
#pragma once

#define WIFI_SSID "SEU_WIFI"
#define WIFI_PASSWORD "SUA_SENHA"

#define MQTT_HOST "192.168.0.10"
#define MQTT_PORT 8883
#define DEVICE_ID "central-01"
#define MQTT_PASSWORD "gerada-pelo-dev_setup"

static const char MQTT_CA_CERT[] = R"PEM(
-----BEGIN CERTIFICATE-----
(CA de desenvolvimento gerada pelo dev_setup)
-----END CERTIFICATE-----
)PEM";
