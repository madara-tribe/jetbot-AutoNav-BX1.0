ros2 launch jetbot_bringup bx_bringup.launch.py
ros2 launch jetbot_base jetbot_base.launch.py

## save map
mkdir -p map01
ros2 run nav2_map_server map_saver_cli -f map01


## command 
## foward
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.6}, angular: {z: 0.0}}" -r 20

# backward
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: -0.8}, angular: {z: 0.0}}" -r 20

# rotate left
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.6}, angular: {z: 0.6}}" -r 20

# rotate right
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.6}, angular: {z: -0.6}}" -r 20

