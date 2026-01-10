import RPi.GPIO as GPIO
import time
import paho.mqtt.client as mqtt

#dane logowania do HiveMQ Cloud
broker = '122b46a3be504b93aebf719517031da1.s1.eu.hivemq.cloud'
port = 8883
username = 'rpikk'
password = 'R3jdLDaeLSb$'

message = 0
msg_received = False

#ustawienie systemu numeracji pinów na BCM
GPIO.setmode(GPIO.BCM)

#pin do kontroli układu
pin_to_circuit = 4

#funkcja przyjmująca numer pinu układu jako parametr
def rc_time (pin_to_circuit):
        #zadeklarowanie zmiennej count
	count = 0
        #ustawienie pinu jako wyjście ze stanem niskim
	GPIO.setup(pin_to_circuit, GPIO.OUT)
	GPIO.output(pin_to_circuit, GPIO.LOW)
        #uśpienie programu na 10ms
	time.sleep(0.1)

        #ustawienie pinu jako wejście i przejście do pętli while
	GPIO.setup(pin_to_circuit, GPIO.IN)

        #pętla będzie wykonywała się do momentu przejścia pinu w stan wysoki
	while (GPIO.input(pin_to_circuit) == GPIO.LOW):
		count += 1
                #jest jasno
		if count <= 1000:
			state_ld = 'L'
                #jest ciemno
		else:
			state_ld = 'D'
        #zwracamy zmienną state_ld, mówiącą, czy w pomieszczeniu jest jasno, czy ciemno
	return state_ld

#funkcja wywoływana po połączeniu z brokerem
def on_connect(client, userdata, flags, rc):
	if rc == 0:
		print("Connected to MQTT broker")
		client.subscribe('topic')
	else:
		print(f"Connection failed. Code: {rc}")

#funkcja wywoływana, gdy pojawi się wiadomość
def on_message(client, userdata, msg):
        global message
        global msg_received
        message = msg.payload.decode()
        print("Message: ", message)
        if message == '0':
                msg_received = False
        elif message == '1':
                msg_received = True

#inicjalizacja klienta MQTT
client = mqtt.Client()
client.username_pw_set(username, password)
client.on_connect = on_connect
client.on_message = on_message
client.tls_set()
client.connect(broker, port)

client.loop_start()

try:
	prev_state_ld = 'L'
	while True:
                #print('kk: ', message, 'mr: ', msg_received)
                if msg_received == True:
                #wywołanie funkcji definiującej, czy jest jasno, czy ciemno
                        state_ld = rc_time(pin_to_circuit)
                        if prev_state_ld != state_ld:
                                client.publish('topic', state_ld)

                        prev_state_ld = state_ld

except KeyboardInterrupt:
	pass
finally:
	GPIO.cleanup()
