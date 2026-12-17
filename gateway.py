"""Pi-only logger and return path, run from the directory with pi.local."""
import time,sqlite3,json
from pathlib import Path
from mqtt_link import connect

class Gateway:
    def __init__(self,path):
        self.db=sqlite3.connect(path,check_same_thread=False)
        self.db.execute('pragma journal_mode=WAL')
        self.db.execute('pragma synchronous=NORMAL')
        self.db.execute('create table if not exists packets(id integer primary key, pi_epoch_ns integer, pi_mono_ns integer, topic text, payload blob, retained integer)')
    def receive(self,client,user,m):
        arrival=time.time_ns(),time.monotonic_ns()
        with self.db:
            self.db.execute('insert into packets values(NULL,?,?,?,?,?)',
                            (*arrival,m.topic,m.payload,int(m.retain)))
        if not m.retain and m.topic in ('hai/out/P1','hai/out/P2','hai/out/P3'):
            rc=client.publish(m.topic.replace('/out/','/rx/'),m.payload).rc
            if rc: print('Forward failed',arrival,rc,flush=True)

if __name__=='__main__':
    cfg=json.loads(Path('pi.local').read_text())
    gate=Gateway(cfg.get('database','hai.sqlite'))
    client=connect(cfg,'gateway',['hai/in/+','hai/out/+'],gate.receive)
    try:
        while client._thread and client._thread.is_alive(): time.sleep(1)
        raise RuntimeError('MQTT loop exited')
    finally:
        client.disconnect()
        client.loop_stop()
        gate.db.close()
