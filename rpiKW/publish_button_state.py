import RPi.GPIO as GPIO
import time
import threading
import paho.mqtt.client as mqtt

#dane logowania do HiveMQ Cloud
broker = '122b46a3be504b93aebf719517031da1.s1.eu.hivemq.cloud'
port = 8883
username = 'rpikw'
password = 'jYV7tRoKeP'

message = ''
msg_received = False

SDI = 24
RCLK = 23
SRCLK = 18

#cztery piny kontrolujące wspólne piny anody 4-częściowych wyświetlaczy 7-segmentowych
placePin = (10, 22, 27, 17)
#tablica kodów segmentów od 0 do 9 w systemie szesnastkowym (wspólna anoda)
number = (0xc0, 0xf9, 0xa4, 0xb0, 0x99, 0x92, 0x82, 0xf8, 0x80, 0x90)

counter = 0
timer1 = 0

#pin dla czerwonej diody
red_led = 2
#pin dla czujnika ruchu
pir_pin = 4
#pin dla przycisku
button_pin = 16
#ustawienie systemu numeracji pinów, BCM to numer logiczny układu scalonego, a nie fizyczne położenie pinu
GPIO.setmode(GPIO.BCM)
#ustawienie przycisku i czujnika ruchu jako piny wejściowego, a diody - jako wyjściowy
GPIO.setup(button_pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(pir_pin, GPIO.IN)
GPIO.setup(red_led, GPIO.OUT)
GPIO.output(red_led, GPIO.LOW)

#funkcja czyszcząca wyświetlacz
#zapisuje wartość 1 osiem razy w polu SDI, aby wyłączyć osiem diod LED na wyświetlaczu i tym samym wymazać wyświetlaną treść
def clearDisplay():
        for i in range(8):
                GPIO.output(SDI, 1)
                GPIO.output(SRCLK, GPIO.HIGH)
                GPIO.output(SRCLK, GPIO.LOW)
        GPIO.output(RCLK, GPIO.HIGH)
        GPIO.output(RCLK, GPIO.LOW)

def hc595_shift(data):
        for i in range(8):
                GPIO.output(SDI, 0x80 & (data << i))
                GPIO.output(SRCLK, GPIO.HIGH)
                GPIO.output(SRCLK, GPIO.LOW)
        GPIO.output(RCLK, GPIO.HIGH)
        GPIO.output(RCLK, GPIO.LOW)

#funkcja wybierająca miejsce wyświetlanej wartości
#za każdym razem należy włączyć tylko jedno miejsce, co jest sygnalizowane stanem wysokim
def pickDigit(digit):
        for i in placePin:
                GPIO.output(i,GPIO.LOW)
        GPIO.output(placePin[digit], GPIO.HIGH)

def timer():
        global counter
        global timer1
        timer1 = threading.Timer(1.0, timer)
        timer1.start()
        counter += 1

#funkcja służąca do ustawienia liczby wyświetlanej na wyświetlaczu po wykryciu ruchu
def loop():
        global message
        global counter
        prev_state_low = 0
        prev_state_high = 1
        while True:
                #wykrycie ruchu
                #if GPIO.input(button_pin) == GPIO.LOW or GPIO.input(pir_pin) == GPIO.LOW:
                if GPIO.input(button_pin) == GPIO.LOW:
                        state_low = 1
                        state_high = 0

                        #uruchomienie 4 segmentu wyświetlacza i wpisanie liczby jedności
                        clearDisplay()
                        pickDigit(0)
                        hc595_shift(number[counter % 10])

                        #uruchomienie 3 segmentu wyświetlacza i wpisanie liczby dziesiątek
                        clearDisplay()
                        pickDigit(1)
                        hc595_shift(number[counter % 100//10])

                        #uruchomienie 2 segmentu wyświetlacza i wpisanie liczby setek
                        clearDisplay()
                        pickDigit(2)
                        hc595_shift(number[counter % 1000//100])

                        #uruchomienie 1 segmentu wyświetlacza i wpisanie liczby tysięcy
                        clearDisplay()
                        pickDigit(3)
                        hc595_shift(number[counter % 10000//1000])

                #koniec wykrywanego ruchu, wyczyszczenie wyświetlacza
                #elif GPIO.input(button_pin) == GPIO.HIGH or GPIO.input(pir_pin) == GPIO.HIGH:
                elif GPIO.input(button_pin) == GPIO.HIGH:
                        state_low = 0
                        state_high = 1
                        clearDisplay()
                        counter = 0

                #zapisanie w zmiennej state wartość 1 albo 0 (wyświetlanej tylko jeden raz) oznaczającej odpowiednio wykrycie ruchu i koniec ruchu
                if prev_state_low != state_low or prev_state_high != state_high:
                        if state_low == 1:
                                state = 1
                        elif state_high == 1:
                                state = 0
                        #opublikowanie wartości stanu na temacie 
                        client.publish('topic', state)

                #zmienne "kontrolne", zapewniające, aby zmiana wartości stanu była publikowana tylko jeden raz
                prev_state_low = state_low
                prev_state_high = state_high

                if message == 'L':
                        GPIO.output(red_led, GPIO.LOW)
                elif message == 'D':
                        GPIO.output(red_led, GPIO.HIGH)

#funkcja ustawiające poszczególne tryby
def setup():
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(SDI, GPIO.OUT)
        GPIO.setup(RCLK, GPIO.OUT)
        GPIO.setup(SRCLK, GPIO.OUT)
        for i in placePin:
                GPIO.setup(i, GPIO.OUT)
        global timer1
        #po interwale czasowym 1.0 nastąpi naliczanie czasu
        timer1 = threading.Timer(1.0, timer)
        timer1.start()

#funkcja "przerywająca" program po naciśnięciu przez użytkownika Ctrl+C
#następuje wyczyszczenie ustawionych wartości i przerwanie timera
def destroy():
        global timer1
        GPIO.cleanup()
        timer1.cancel()

#funkcja wywoływana po połączeniu z brokerem
def on_connect(client, userdata, flags, rc):
        if rc == 0:
                print("Connected to MQTT broker")
                client.subscribe('topic')
        else:
                print(f"Connect error. Code: {rc}")

def on_message(client, userdata, msg):
        global message
        global msg_received
        message = msg.payload.decode()
        print("Message: ", message)
        msg_received = True

if __name__ == '__main__':                        
        #inicjalizacja klienta MQTT
        client = mqtt.Client()
        client.username_pw_set(username, password)
        client.on_connect = on_connect
        client.on_message = on_message
        client.tls_set()
        client.connect(broker, port)
        client.loop_start()
        
        #inicjalizacja timera
        setup()
        try:
                #pętla czekająca na wykrycie ruchu i uruchamiająca timer
                loop()
        except KeyboardInterrupt:
                #przerwanie programu
                destroy()
