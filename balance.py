# Self-balancing robot: Raspberry Pi Pico + MPU6050 + 2x FS90R servos
#
#   import balance
#   balance.check()        # print the tilt angle, motors off
#   balance.run()          # balance, with the settings below
#   balance.run(kp=0.08)   # try other tuning values without editing the file

from machine import Pin, PWM, I2C
import struct, time, math

# ================= SETTINGS =================
LEFT_PIN = 14
RIGHT_PIN = 15
STOP_LEFT = 1500      # pulse (us) where the left servo is still; change to stop creep
STOP_RIGHT = 1500     # same for the right servo
DIR_LEFT = 1          # the servos face opposite ways, so one is reversed
DIR_RIGHT = -1
RANGE_US = 580        # pulse change for full speed (600 us from stop incl. deadband)
DEADBAND_US = 20      # jumps over the servo's dead zone around stop
SERVO_HZ = 50         # servo updates per second (100 was tested and was worse)
MAX_SPEED = 1.0       # speed limit, 0 to 1

GYRO_SIGN = -1        # found in the tilt recording
SAVED_GYRO_BIAS = 10  # measured gyro Z offset at rest; used if calibration can't finish
TARGET = 33.0        # best run: 26.6 s stretch, 49.4 of 90 s
KP = 0.08
KI = 0.0
KD = 0.008
INTEGRAL_LIMIT = 3.0  # caps the Ki push at KI*3 = 0.3 power (earlier overshoot was at 4.0)
INTEGRAL_START = 0.0  # tried +1.2 to cancel servo creep: overshot, run was worse
BALANCE_SIGN = 1      # set to -1 if the wheels drive away from the lean

FALL_ANGLE = 35       # motors stop past this tilt from TARGET
AUTO_TARGET = False   # target = the angle you hold it still at before it starts
TARGET_MIN = -30      # auto target must be between these (rules out lying down)
TARGET_MAX = 70
ARM_ANGLE = 8         # (fixed target) hold it within this of TARGET to start
ARM_HOLD_MS = 500     # hold still this long to start
ARM_MAX_RATE = 45     # ...and not swinging faster than this (deg/s)
RUN_SECONDS = 60      # motors stop after this long
LOOP_MS = 10          # 100 loops per second
ALPHA = 0.99          # complementary filter: trust in gyro vs accelerometer
OUT_SLEW = 1.0        # max change in motor power per loop (ramps instead of jumping)
RATE_FILTER = 0.0     # smooths the gyro rate used by Kd (0 = none, closer to 1 = smoother)
KS = 0.0              # speed feedback: degrees of lean against the motion per unit of speed (0 = off)
BACK_GAIN = 1.0       # extra power when catching a backward lean (backward falls are the worst)
SPEED_FILTER = 0.98   # how slowly the speed estimate follows motor power (0.98 = about 0.5 s)
SPEED_MAX_SHIFT = 5.0 # most the target can move because of speed feedback (degrees)
# ============================================

ADDR = 0x68
i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=400000)


def mpu_init():
    for _ in range(5):
        try:
            i2c.writeto_mem(ADDR, 0x6B, b'\x00')   # wake up
            i2c.writeto_mem(ADDR, 0x1A, b'\x03')   # low-pass filter ~44 Hz
            return True
        except OSError:
            time.sleep_ms(50)
    return False


def read():
    ax, ay, az, t, gx, gy, gz = struct.unpack('>7h', i2c.readfrom_mem(ADDR, 0x3B, 14))
    return ax, ay, gz


def acc_angle(ax, ay):
    return math.degrees(math.atan2(ax, -ay))


def calibrate(tries=3):
    """Average the gyro at rest. Falls back to SAVED_GYRO_BIAS if the robot won't keep still."""
    for _ in range(tries):
        s = s2 = 0.0
        n = 0
        a0 = a = None
        for _ in range(300):
            try:
                ax, ay, gz = read()
            except OSError:
                continue
            s += gz
            s2 += gz * gz
            n += 1
            a = acc_angle(ax, ay)
            if a0 is None:
                a0 = a
            time.sleep_ms(3)
        if n > 250:
            mean = s / n
            sd = math.sqrt(max(0, s2 / n - mean * mean))
            if sd < 60 and abs(a - a0) < 3:
                return mean
        print('Robot moved during calibration - keep it still. Retrying...')
    print('Using saved gyro bias %d' % SAVED_GYRO_BIAS)
    return SAVED_GYRO_BIAS


def make_servos():
    l = PWM(Pin(LEFT_PIN)); l.freq(SERVO_HZ)
    r = PWM(Pin(RIGHT_PIN)); r.freq(SERVO_HZ)
    return l, r


def set_servo(servo, stop_us, direction, speed):
    if speed == 0:
        us = stop_us
    else:
        sign = 1 if speed > 0 else -1
        us = stop_us + direction * sign * (DEADBAND_US + abs(speed) * RANGE_US)
    servo.duty_ns(int(us * 1000))


def drive(l, r, speed):
    speed = max(-MAX_SPEED, min(MAX_SPEED, speed))
    set_servo(l, STOP_LEFT, DIR_LEFT, speed)
    set_servo(r, STOP_RIGHT, DIR_RIGHT, speed)


def check(seconds=10):
    """Print the tilt angle. Motors stay off."""
    if not mpu_init():
        print('MPU6050 NOT FOUND - check wiring')
        return
    print('Calibrating - keep still...')
    time.sleep(1)
    bias = calibrate()
    ax, ay, gz = read()
    angle = acc_angle(ax, ay)
    t_last = time.ticks_us()
    t_end = time.ticks_add(time.ticks_ms(), seconds * 1000)
    n = 0
    while time.ticks_diff(t_end, time.ticks_ms()) > 0:
        ax, ay, gz = read()
        now = time.ticks_us()
        dt = time.ticks_diff(now, t_last) / 1e6
        t_last = now
        rate = GYRO_SIGN * (gz - bias) / 131.0
        acc = acc_angle(ax, ay)
        angle = ALPHA * (angle + rate * dt) + (1 - ALPHA) * acc
        n += 1
        if n % 20 == 0:
            print('acc:%.1f angle:%.1f rate:%.1f' % (acc, angle, rate))
        time.sleep_ms(LOOP_MS)


def capture_target(default):
    """Average the angle for 2 s while the robot is held at its balance point."""
    print('Hold it upright ON ITS WHEELS at the balance point - measuring in 2 s...')
    time.sleep(2)
    vals = []
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < 2000:
        try:
            ax, ay, gz = read()
            vals.append(acc_angle(ax, ay))
        except OSError:
            pass
        time.sleep_ms(10)
    if not vals:
        print('No readings - using target %.1f' % default)
        return default
    m = sum(vals) / len(vals)
    if abs(m - default) > 10:
        print('Measured %.1f is too far from %.1f - ignoring it' % (m, default))
        return default
    print('Target set to %.1f' % m)
    return m


def run(kp=None, ki=None, kd=None, target=None, sign=None, seconds=None, capture=False, auto=None, ks=None):
    kp = KP if kp is None else kp
    ki = KI if ki is None else ki
    kd = KD if kd is None else kd
    target = TARGET if target is None else target
    sign = BALANCE_SIGN if sign is None else sign
    seconds = RUN_SECONDS if seconds is None else seconds
    ks = KS if ks is None else ks
    if auto is None:
        auto = AUTO_TARGET and target == TARGET   # a target you pass in turns auto off

    if not mpu_init():
        print('MPU6050 NOT FOUND - check wiring')
        return

    l, r = make_servos()
    drive(l, r, 0)                          # motors off first
    try:
        print('Calibrating - keep still...')
        time.sleep(1)
        bias = calibrate()
        if capture:
            target = capture_target(target)
        ax, ay, gz = read()
        angle = acc_angle(ax, ay)
        print('Ready. kp=%s ki=%s kd=%s ks=%s target=%.1f sign=%s' % (kp, ki, kd, ks, target, sign))
        print('Stand it upright to start.')

        armed = False
        hold_start = None
        hold_sum = 0.0
        hold_n = 0
        integral = 0.0
        rate_f = 0.0
        last_out = 0.0
        speed_est = 0.0
        t_last = time.ticks_us()
        t_end = time.ticks_add(time.ticks_ms(), seconds * 1000)
        n = 0

        while time.ticks_diff(t_end, time.ticks_ms()) > 0:
            t_loop = time.ticks_ms()
            out = 0.0
            try:
                ax, ay, gz = read()
            except OSError:
                drive(l, r, 0)
                armed = False
                integral = 0.0
                print('SENSOR FAIL - motors off')
                last_out = 0.0
                time.sleep_ms(100)
                t_last = time.ticks_us()
                continue

            now = time.ticks_us()
            dt = min(time.ticks_diff(now, t_last) / 1e6, 0.1)
            t_last = now
            rate = GYRO_SIGN * (gz - bias) / 131.0
            rate_f = RATE_FILTER * rate_f + (1 - RATE_FILTER) * rate   # smoothed for the Kd term
            angle = ALPHA * (angle + rate * dt) + (1 - ALPHA) * acc_angle(ax, ay)
            err = angle - target

            if not armed:
                drive(l, r, 0)
                # start only after being held steadily, not while swinging through
                if auto:
                    ok = TARGET_MIN < angle < TARGET_MAX and abs(rate) < ARM_MAX_RATE
                else:
                    ok = abs(err) < ARM_ANGLE and abs(rate) < ARM_MAX_RATE
                if ok:
                    if hold_start is None:
                        hold_start = time.ticks_ms()
                        hold_sum = 0.0
                        hold_n = 0
                    hold_sum += angle
                    hold_n += 1
                    if time.ticks_diff(time.ticks_ms(), hold_start) >= ARM_HOLD_MS:
                        if auto:
                            target = hold_sum / hold_n   # the angle you were holding it at
                        armed = True
                        integral = INTEGRAL_START
                        speed_est = 0.0
                        hold_start = None
                        print('ARMED - target %.1f' % target)
                else:
                    hold_start = None
            elif abs(err) > FALL_ANGLE:
                drive(l, r, 0)
                armed = False
                print('FELL - motors off. Stand it upright to restart.')
            else:
                # speed feedback: estimate how fast it is rolling from recent motor power,
                # and aim to lean slightly against that motion so it slows down
                speed_est = SPEED_FILTER * speed_est + (1 - SPEED_FILTER) * last_out
                shift = max(-SPEED_MAX_SHIFT, min(SPEED_MAX_SHIFT, -ks * sign * speed_est))
                err = angle - (target + shift)
                integral = max(-INTEGRAL_LIMIT, min(INTEGRAL_LIMIT, integral + err * dt))
                want = sign * (kp * err + ki * integral + kd * rate_f)
                if want * sign > 0:   # correcting a BACKWARD lean (angle above target)
                    want *= BACK_GAIN

                want = max(-MAX_SPEED, min(MAX_SPEED, want))
                # ramp toward the wanted power instead of jumping (no sudden surges)
                out = max(last_out - OUT_SLEW, min(last_out + OUT_SLEW, want))
                drive(l, r, out)
            last_out = out

            n += 1
            if n % 20 == 0:
                print('angle:%.1f err:%.1f out:%.2f spd:%.2f %s' % (angle, err, out, speed_est, 'ON' if armed else 'off'))

            wait = LOOP_MS - time.ticks_diff(time.ticks_ms(), t_loop)
            if wait > 0:
                time.sleep_ms(wait)

        print('Time limit reached - motors off')
    finally:
        drive(l, r, 0)
        time.sleep_ms(100)
        l.deinit()      # no signal at all = FS90R fully stopped, no creep
        r.deinit()
