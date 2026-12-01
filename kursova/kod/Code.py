#!/usr/bin/env python3

import time
from ev3dev2.motor import LargeMotor, MoveTank, OUTPUT_A, OUTPUT_B, OUTPUT_C, SpeedPercent
from ev3dev2.sensor import INPUT_1, INPUT_2, INPUT_4, INPUT_5, INPUT_6
from ev3dev2.sensor.lego import UltrasonicSensor, GyroSensor
from ev3dev2.sensor.virtual import Pen

# ---------- Settings (tune these) ----------
SPEED       = 40    # forward speed, %
TURN_SPEED  = 40    # max pivot speed, %
KP_GYRO     = 0.8   # straight-line correction
FRONT_STOP  = 5    # cm: wall ahead -> turn right
LEFT_OPEN   = 16    # cm: left reading above this = opening
NUDGE_TIME  = 0.9   # s: drive on before turning left (so the robot's centre reaches the opening)
ENTER_TIME  = 0.6    # s: drive on after turning left (ignore left sensor, get into the corridor)
DEBUG       = False

# ---------- Hardware ----------
tank     = MoveTank(OUTPUT_A, OUTPUT_B)
us_front = UltrasonicSensor(INPUT_1)
us_left  = UltrasonicSensor(INPUT_4)
gyro     = GyroSensor(INPUT_2)

motorC  = LargeMotor(OUTPUT_C)
pen_in5 = Pen(INPUT_5)
pen_in6 = Pen(INPUT_6)
pen_in5.down()
pen_in6.down()
motorC.on(SpeedPercent(75))

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

# ---------- Timer ----------
start_time = time.time()
last_print_sec = 0

def update_timer():
    """Prints the count every second without pausing or blocking movement."""
    global last_print_sec
    elapsed_sec = int(time.time() - start_time)
    if elapsed_sec > last_print_sec:
        last_print_sec = elapsed_sec
        print("Timer: {}s".format(elapsed_sec), flush=True)

gyro.reset()
time.sleep(1)
hdg = gyro.angle        # target heading (right turn = +90, left turn = -90)

# ---------- Motion ----------
def forward():
    """One step straight, holding the heading with the gyro."""
    update_timer()
    c = clamp(KP_GYRO * (hdg - gyro.angle), -10, 10)
    tank.on(SpeedPercent(SPEED + c), SpeedPercent(SPEED - c))

def drive_for(seconds):
    """Drive straight for a time, but stop early if a wall appears ahead."""
    end = time.time() + seconds
    while time.time() < end and us_front.distance_centimeters > FRONT_STOP:
        forward()
        time.sleep(0.02)
    tank.off()

def turn(delta):
    """Pivot in place by delta degrees (+ right, - left)."""
    global hdg
    hdg += delta
    while abs(hdg - gyro.angle) > 1:
        update_timer()
        err = hdg - gyro.angle
        sp = clamp(abs(err) * 0.5, 8, TURN_SPEED)
        tank.on(SpeedPercent(sp if err > 0 else -sp),
                SpeedPercent(-sp if err > 0 else sp))
        time.sleep(0.01)
    tank.off()
    time.sleep(0.2)
    update_timer()

# ---------- Main loop: left-hand rule ----------
while True:
    update_timer()

    front = us_front.distance_centimeters
    left  = us_left.distance_centimeters

    if DEBUG:
        print("front=%.0f left=%.0f hdg=%d" % (front, left, hdg), flush=True)

    if left > LEFT_OPEN:
        # 1) Opening on the left -> always take it
        drive_for(NUDGE_TIME)
        turn(-90)
        drive_for(ENTER_TIME)        # blind drive so it can't re-trigger itself
    elif front > FRONT_STOP:
        # 2) Left is a wall, front is clear -> straight
        forward()
    else:
        # 3) Left and front blocked -> turn right (twice in a dead end = U-turn)
        tank.off()
        turn(90)

    time.sleep(0.02)
