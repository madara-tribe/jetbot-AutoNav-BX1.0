from time import sleep

from jetbot import Robot

print("Creating Robot...")
robot = Robot()
print("Robot created!")

# --- Step 1: forward ---
print("Forward")
robot.forward(0.3)  # speed 0.0 ~ 1.0
sleep(1.0)
robot.stop()
sleep(0.5)

# --- Step 2: backward ---
print("Backward")
robot.backward(0.3)
sleep(1.0)
robot.stop()
sleep(0.5)

# --- Step 3: left ---
print("Left")
robot.left(0.3)
sleep(1.0)
robot.stop()
sleep(0.5)

# --- Step 4: right ---
print("Right")
robot.right(0.3)
sleep(1.0)
robot.stop()

print("Done.")
