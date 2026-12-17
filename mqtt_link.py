import socket
import json,queue,threading,time,re
from pathlib import Path
import paho.mqtt.client as mqtt

def connect(cfg,user,topics,callback):
    ready=threading.Event()
    client=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,client_id='hai-'+user)
    client.username_pw_set(user,cfg['password'])
    def connected(c,u,flags,reason,props):
        c.socket().setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        if not reason.is_failure: c.subscribe([(t,0) for t in topics])
    def subscribed(c,u,mid,codes,props):
        if codes and not any(x.is_failure for x in codes): ready.set()
    client.on_connect=connected
    client.on_subscribe=subscribed
    client.on_message=callback
    client.connect(cfg['host'],cfg.get('port',1883),30)
    client.loop_start()
    if not ready.wait(10):
        client.disconnect()
        client.loop_stop()
        raise RuntimeError('Check broker address, user, password and ACL')
    return client

class Link:
    def __init__(self):
        cfg=json.loads(Path('pc.local').read_text())
        self.chips=cfg['chips']
        if (set(self.chips)!={'P1','P2','P3'} or len(set(self.chips.values()))!=3 or
            not all(re.fullmatch('[0-9a-f]{6}',v) for v in self.chips.values())):
            raise ValueError('Enter three distinct six-digit ESP8266 chip IDs')
        self.queue=queue.SimpleQueue()
        self.client=connect(cfg,'pc',['hai/rx/+'],self.receive)
    def receive(self,c,u,m):
        if not m.retain:
            self.queue.put((time.monotonic(),m.topic.split('/')[-1],
                            m.payload.decode('ascii',errors='replace')))
    def send(self,p,b,i):
        if self.client.publish('hai/in/'+p,b).rc!=mqtt.MQTT_ERR_SUCCESS:
            raise ConnectionError('MQTT publish failed')
    def drain(self,t):
        while True:
            try: yield self.queue.get_nowait()
            except queue.Empty: break
    def close(self):
        self.client.disconnect()
        self.client.loop_stop()
