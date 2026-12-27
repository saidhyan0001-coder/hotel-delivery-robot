"""Confirmed physical architecture, sensor-only by default.
Manual motor commissioning is independent; optional Nav2 is planning/output-only.
"""
import os
from pathlib import Path
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

def configuration(context):
    def value(name):
        return LaunchConfiguration(name).perform(context)
    def enabled(name):
        return value(name).lower() == 'true'
    if not value('esp32_port') or not value('lidar_port') or not value('camera_device'):
        raise RuntimeError('Specify distinct stable USB serial/video paths for ESP32, YDLIDAR and USB camera')
    if value('esp32_port') == value('lidar_port'):
        raise RuntimeError('ESP32 and LiDAR cannot use the same serial device')
    if enabled('enable_mapping') or enabled('enable_navigation'):
        if not enabled('commissioned_hardware') or not Path(value('measured_urdf')).is_file():
            raise RuntimeError('Mapping/navigation requires measured sensor transforms and a verified URDF')
    if enabled('enable_navigation'):
        if not enabled('enable_mapping') or not Path(value('physical_nav2_params')).is_file():
            raise RuntimeError('Navigation requires scan mapping and commissioned Nav2 parameters')
    if enabled('enable_motors'):
        if not enabled('commissioned_hardware') or not Path(value('motor_config')).is_file():
            raise RuntimeError('Motor output requires verified driver configuration and independent E-stop')
    # Explicit target URDF can override illustrative simulator geometry.
    if value('measured_urdf'):
        description = Path(value('measured_urdf')).read_text()
    else:
        import xacro
        description = xacro.process_file(os.path.join(get_package_share_directory('hotel_robot_description'),
                                         'urdf', 'hotel_robot.urdf.xacro')).toxml()
    return [
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             parameters=[{'robot_description': description, 'use_sim_time': False}]),
        Node(package='joint_state_publisher', executable='joint_state_publisher'),
    ]

def generate_launch_description():
    config = os.path.join(get_package_share_directory('hotel_robot_navigation'), 'config')
    arg = LaunchConfiguration
    defaults = {
        'esp32_port': '', 'lidar_port': '', 'camera_device': '',
        'camera_info_url': '', 'camera_pixel_format': 'yuyv',
        'lidar_params': os.path.join(config, 'ydlidar_x2.yaml'),
        'registry_file': os.path.join(config, 'room_registry.example.json'),
        'measured_urdf': '', 'commissioned_hardware': 'false',
        'enable_mapping': 'false', 'enable_navigation': 'false',
        'enable_voice': 'false', 'voice_port': '8080', 'ollama_model': 'tinyllama',
        'enable_guest_app': 'false', 'guest_app_port': '8081',
        'physical_nav2_params': '', 'enable_motors': 'false', 'motor_config': '',
    }
    return LaunchDescription([
        *[DeclareLaunchArgument(k, default_value=v) for k, v in defaults.items()],
        OpaqueFunction(function=configuration),
        Node(package='ydlidar_ros2_driver', executable='ydlidar_ros2_driver_node',
             name='ydlidar_ros2_driver_node', output='screen',
             parameters=[arg('lidar_params'), {'port': arg('lidar_port'), 'use_sim_time': False}]),
        Node(package='hotel_robot_hardware', executable='esp32_sensor_bridge',
             output='screen', parameters=[{'port': arg('esp32_port')}]),
        Node(package='usb_cam', executable='usb_cam_node_exe', namespace='front_camera',
             name='usb_cam', output='screen',
             parameters=[{'video_device': arg('camera_device'), 'camera_name': 'front_camera',
                          'camera_info_url': arg('camera_info_url'), 'frame_id': 'front_camera_optical_frame',
                          'pixel_format': arg('camera_pixel_format'), 'image_width': 640,
                          'image_height': 480, 'framerate': 15.0}]),
        Node(package='hotel_robot_perception', executable='door_apriltag_detector',
             output='screen', parameters=[{'registry_file': arg('registry_file')}]),
        Node(package='cartographer_ros', executable='cartographer_node',
             condition=IfCondition(arg('enable_mapping')), output='screen',
             arguments=['-configuration_directory', config, '-configuration_basename', 'cartographer_x2_mapping.lua'],
             remappings=[('scan', '/scan')]),
        Node(package='cartographer_ros', executable='cartographer_occupancy_grid_node',
             condition=IfCondition(arg('enable_mapping')), output='screen',
             arguments=['-resolution', '0.05', '-publish_period_sec', '1.0']),
        Node(package='hotel_robot_hardware', executable='scan_odometry',
             condition=IfCondition(arg('enable_mapping')), output='screen'),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(get_package_share_directory('nav2_bringup'),
                                                       'launch', 'navigation_launch.py')),
            condition=IfCondition(arg('enable_navigation')),
            launch_arguments={'use_sim_time': 'false', 'params_file': arg('physical_nav2_params'),
                              'autostart': 'true'}.items()),
        Node(package='vapi_llm_interface', executable='vapi_ros_bridge_node',
             output='screen', condition=IfCondition(arg('enable_voice')),
             parameters=[{'use_sim_time': False, 'allow_submission': False,
                          'registry_file': arg('registry_file'), 'ollama_model': arg('ollama_model'),
                          'webhook_port': ParameterValue(arg('voice_port'), value_type=int),
                          'enable_guest_app': ParameterValue(arg('enable_guest_app'), value_type=bool),
                          'guest_app_port': ParameterValue(arg('guest_app_port'), value_type=int)}]),
        # Nav2 /cmd_vel does NOT reach motor hardware in this commissioning launch.
        Node(package='hotel_robot_hardware', executable='four_motor_driver',
             output='screen', condition=IfCondition(arg('enable_motors')),
             parameters=[{'driver_config': arg('motor_config'), 'command_topic': '/manual_cmd_vel'}]),
    ])
