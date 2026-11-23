"""Constants for experimental BRISE cloud integration."""
from datetime import timedelta

DOMAIN = "brise_cloud"
NAME = "BRISE Cloud (experimental)"
DEFAULT_APP_ID = "1735958366659872"  # Android BRISE 2.28.5 res/string/facebook_app_id
DEFAULT_POLL = timedelta(seconds=60)
CONF_BASE_URL = "base_url"
CONF_ACCOUNT_ID = "account_id"
CONF_APP_ID = "app_id"
CONF_DEVICE_ID = "device_id"
CONF_DEVICE_KEY = "device_key"
CONF_DEVICES = "devices"
CONF_VID = "vid"
CONF_VPC = "vpc"
CONF_OAUTH_TYPE = "oauth_type"
CONF_OAUTH_TOKEN = "oauth_token"
CONF_FORCE_LOGIN = "force_login"
CONF_CLIENT_TOKEN = "client_token"
C200_VID = "1011"  # Confirmed in C200 cmdRep and native Android mode commands
C200_IID = "00"   # Confirmed in captured /machine/command requests
MODE_COMMANDS = {
    "Uit": "F1200100",
    "Auto": "F1200101",
    "Eco": "F1200102",
    "Turbo": "F1200103",
    "BRISE": "F1200104",
}
