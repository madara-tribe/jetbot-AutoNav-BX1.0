# jetbot_motor.py
import atexit

import traitlets
from Adafruit_MotorHAT import Adafruit_MotorHAT
from traitlets.config.configurable import Configurable


class Motor(Configurable):
    value = traitlets.Float()
    alpha = traitlets.Float(default_value=1.0).tag(config=True)
    beta = traitlets.Float(default_value=0.0).tag(config=True)

    def __init__(self, driver, channel, *args, **kwargs):
        super(Motor, self).__init__(*args, **kwargs)

        self._driver = driver
        self._motor = self._driver.getMotor(channel)

        # JetBot/Waveshare board uses different PWM channels per motor
        if channel == 1:
            self._ina = 1
            self._inb = 0
        else:
            self._ina = 2
            self._inb = 3

        atexit.register(self._release)

    @traitlets.observe("value")
    def _observe_value(self, change):
        self._write_value(change["new"])

    def _write_value(self, value: float):
        """Set motor value in range [-1, 1]."""
        mapped_value = int(255.0 * (self.alpha * value + self.beta))
        speed = min(max(abs(mapped_value), 0), 255)

        self._motor.setSpeed(speed)

        if mapped_value < 0:
            self._motor.run(Adafruit_MotorHAT.FORWARD)
            self._driver._pwm.setPWM(self._ina, 0, 0)
            self._driver._pwm.setPWM(self._inb, 0, speed * 16)
        else:
            self._motor.run(Adafruit_MotorHAT.BACKWARD)
            self._driver._pwm.setPWM(self._ina, 0, speed * 16)
            self._driver._pwm.setPWM(self._inb, 0, 0)

    def _release(self):
        """Stops motor by releasing control."""
        self._motor.run(Adafruit_MotorHAT.RELEASE)
        self._driver._pwm.setPWM(self._ina, 0, 0)
        self._driver._pwm.setPWM(self._inb, 0, 0)
