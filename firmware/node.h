#include <ESP8266WiFi.h>
#include <PubSubClient.h>
#include "secrets.h"
WiFiClient net;
PubSubClient mqtt(net);
struct Sample { char packet[161]; };
Sample historyRing[16];
uint8_t cursor=0;
char chip[9];
void receiveFrame(char* topic, byte* bytes, unsigned int n) {
  if (!n || n>160 || strcmp(topic,"hai/in/" STATION)) return;
  char *p=historyRing[cursor].packet;
  memcpy(p,bytes,n);
  p[n]=0;
  cursor=(cursor+1)%16;
  char reply[180];
  snprintf(reply,sizeof(reply),"%s|%s",chip,p);
  mqtt.publish("hai/out/" STATION,reply,false);
}
void setup(){
  Serial.begin(115200);
  delay(350); Serial.println(ESP.getResetReason());
  snprintf(chip,sizeof(chip),"%06x",ESP.getChipId());
  Serial.printf("\n" STATION " chip=%s\n",chip);
  WiFi.persistent(false);
  WiFiClient::setDefaultNoDelay(true);
  #ifdef LAB_HOST
  WiFi.mode(WIFI_AP);
  IPAddress ip(192,168,79,LOCAL_OCTET);
  WiFi.softAPConfig(ip,ip,IPAddress(255,255,255,0));
  WiFi.softAP(WIFI_NAME,WIFI_KEY,6,false,4);
  #else
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  #ifdef LOCAL_OCTET
  WiFi.config(IPAddress(192,168,79,LOCAL_OCTET),IPAddress(192,168,79,1),IPAddress(255,255,255,0));
  #endif
  WiFi.setOutputPower(17);
  WiFi.setSleepMode(WIFI_NONE_SLEEP);
  #ifdef LAB_SCAN
  int networks=WiFi.scanNetworks(false,true);
  Serial.printf("scan=%d\n",networks);
  for(int n=0;n<networks;n++) Serial.printf("wifi %s ch=%d rssi=%d\n",WiFi.SSID(n).c_str(),WiFi.channel(n),WiFi.RSSI(n));
  WiFi.scanDelete();
  #endif
  #ifdef LAB_BSSID
  static uint8_t apid[]=LAB_BSSID;
  WiFi.begin(WIFI_NAME,WIFI_KEY,6,apid);
  #else
  WiFi.begin(WIFI_NAME,WIFI_KEY);
  #endif
  #endif
  mqtt.setBufferSize(256);
  mqtt.setServer(BROKER,1883);
  mqtt.setCallback(receiveFrame);
}
void loop(){
  #ifndef LAB_HOST
  if(WiFi.status()!=WL_CONNECTED){ delay(500); Serial.printf("status=%d\n",WiFi.status()); return; }
  #endif
  if(!mqtt.connected()){
    if(!mqtt.connect("hai-" STATION,STATION,BOARD_KEY) ||
       !mqtt.subscribe("hai/in/" STATION)){ mqtt.disconnect(); delay(1500); return; }
  }
  mqtt.loop();
  delay(1);
}
