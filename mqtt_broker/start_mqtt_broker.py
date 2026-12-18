import asyncio
import logging
from amqtt.broker import Broker

logging.basicConfig(level=logging.INFO)

config = {
    'listeners': {
        'default': {
            'type': 'tcp',
            'bind': '0.0.0.0:1883',
        }
    },
    'sys_interval': 20,
    'auth': {
        'allow-anonymous': True,
        'plugins': ['auth_anonymous']
    },
    'topic-check': {
        'enabled': False
    }
}

async def main():
    broker = Broker(config)
    await broker.start()
    print("\n" + "=" * 50)
    print(">>> MQTT BROKER AKTIF! (Port: 1883) <<<")
    print("ESP32 ve Mobil Uygulama artik baglanabilir.")
    print("=" * 50 + "\n")
    while True:
        await asyncio.sleep(3600)

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
