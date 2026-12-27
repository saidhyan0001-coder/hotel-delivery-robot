"""Select exactly one map -> odom authority (Cartographer, SLAM Toolbox, or AMCL)."""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node


def validate_map(context):
    if LaunchConfiguration('mapping_mode').perform(context) == 'localization':
        path = LaunchConfiguration('map').perform(context)
        if not path or not os.path.isfile(path):
            raise RuntimeError("localization mode requires an existing saved map YAML")
    return []


def generate_launch_description():
    config = os.path.join(get_package_share_directory('hotel_robot_navigation'), 'config')
    sim_time = LaunchConfiguration('use_sim_time')
    mode = LaunchConfiguration('mapping_mode')
    saved_map = LaunchConfiguration('map')
    def is_mode(value):
        return IfCondition(PythonExpression(["'", mode, "' == '", value, "'"]))

    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='true'),
        DeclareLaunchArgument('mapping_mode', default_value='cartographer',
                              choices=['cartographer', 'slam_toolbox', 'localization']),
        DeclareLaunchArgument('map', default_value='', description='Saved map YAML for localization mode'),
        OpaqueFunction(function=validate_map),
        Node(package='cartographer_ros', executable='cartographer_node',
             name='cartographer_node', output='screen', condition=is_mode('cartographer'),
             parameters=[{'use_sim_time': sim_time}],
             arguments=['-configuration_directory', config, '-configuration_basename', 'cartographer_2d.lua'],
             remappings=[('scan', '/scan'), ('odom', '/odometry/filtered')]),
        Node(package='cartographer_ros', executable='cartographer_occupancy_grid_node',
             name='cartographer_occupancy_grid_node', output='screen', condition=is_mode('cartographer'),
             parameters=[{'use_sim_time': sim_time}],
             arguments=['-resolution', '0.05', '-publish_period_sec', '1.0']),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(get_package_share_directory('slam_toolbox'),
                                                       'launch', 'online_async_launch.py')),
            condition=is_mode('slam_toolbox'),
            launch_arguments={'use_sim_time': sim_time,
                              'slam_params_file': os.path.join(config, 'slam.yaml')}.items()),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(get_package_share_directory('nav2_bringup'),
                                                       'launch', 'localization_launch.py')),
            condition=is_mode('localization'),
            launch_arguments={'use_sim_time': sim_time, 'map': saved_map,
                              'params_file': os.path.join(config, 'nav2_params.yaml'),
                              'autostart': 'true'}.items()),
    ])
