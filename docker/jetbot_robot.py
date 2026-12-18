# jetbot_robot.py
import traitlets
from Adafruit_MotorHAT import Adafruit_MotorHAT
from traitlets.config.configurable import SingletonConfigurable

from .motor import Motor


class Robot(SingletonConfigurable):
    left_motor = traitlets.Instance(Motor)
    right_motor = traitlets.Instance(Motor)

    i2c_bus = traitlets.Integer(default_value=1).tag(config=True)
    left_motor_channel = traitlets.Integer(default_value=1).tag(config=True)
    left_motor_alpha = traitlets.Float(default_value=1.0).tag(config=True)
    right_motor_channel = traitlets.Integer(default_value=2).tag(config=True)
    right_motor_alpha = traitlets.Float(default_value=1.0).tag(config=True)

    def __init__(self, *args, **kwargs):
        super(Robot, self).__init__(*args, **kwargs)
        self.motor_driver = Adafruit_MotorHAT(i2c_bus=self.i2c_bus)

        self.left_motor = Motor(
            self.motor_driver,
            channel=self.left_motor_channel,
            alpha=self.left_motor_alpha,
        )
        self.right_motor = Motor(
            self.motor_driver,
            channel=self.right_motor_channel,
            alpha=self.right_motor_alpha,
        )

    def set_motors(self, left_speed: float, right_speed: float):
        self.left_motor.value = left_speed
        self.right_motor.value = right_speed

    def forward(self, speed: float = 1.0):
        self.set_motors(speed, speed)

    def backward(self, speed: float = 1.0):
        self.set_motors(-speed, -speed)

    def left(self, speed: float = 1.0):
        self.set_motors(-speed, speed)

    def right(self, speed: float = 1.0):
        self.set_motors(speed, -speed)

    def stop(self):
        self.set_motors(0.0, 0.0)
