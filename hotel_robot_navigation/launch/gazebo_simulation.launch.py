import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument, Shutdown
from launch.conditions import IfCondition, UnlessCondition
from launch_ros.parameter_descriptions import ParameterValue
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import xacro

def generate_launch_description():
    pkg_description = get_package_share_directory('hotel_robot_description')
    pkg_navigation = get_package_share_directory('hotel_robot_navigation')
    pkg_gazebo_ros = get_package_share_directory('gazebo_ros')
    pkg_nav2 = get_package_share_directory('nav2_bringup')

    default_world_file = os.path.join(pkg_navigation, 'worlds', 'hotel_lounge.world')
    world_file = LaunchConfiguration('world')
    nav2_params_file = os.path.join(pkg_navigation, 'config', 'nav2_params.yaml')
    ekf_params_file = os.path.join(pkg_navigation, 'config', 'ekf.yaml')

    # Parse URDF/Xacro
    xacro_file = os.path.join(pkg_description, 'urdf', 'hotel_robot.urdf.xacro')
    # Evaluate the explicit guard flag at launch time; default retains /cmd_vel.
    enable_sim_guard = LaunchConfiguration('enable_sim_guard')

    # Launch Configurations
    use_sim_time = LaunchConfiguration('use_sim_time', default='true')
    gui = LaunchConfiguration('gui')

    # 1. Gazebo Server & Client
    launch_gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_gazebo_ros, 'launch', 'gazebo.launch.py')
        ),
        launch_arguments={'world': world_file, 'gui': gui}.items()
    )

    # 2. Robot State Publisher Node
    # Construct the original simulation description exactly as before. The guarded
    # variant has one different cmd_vel remap and launches only when opted in.
    robot_description_config = xacro.process_file(
        xacro_file, mappings={'simulation': 'true', 'guarded_velocity': 'false'}
    ).toxml()
    guarded_description_config = xacro.process_file(
        xacro_file, mappings={'simulation': 'true', 'guarded_velocity': 'true'}
    ).toxml()
    node_robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen', condition=UnlessCondition(enable_sim_guard),
        parameters=[{'robot_description': robot_description_config, 'use_sim_time': use_sim_time}]
    )
    node_guarded_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen', condition=IfCondition(enable_sim_guard),
        parameters=[{'robot_description': guarded_description_config, 'use_sim_time': use_sim_time}]
    )

    # 3. Spawn Robot Entity in Gazebo
    node_spawn_entity = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        arguments=['-topic', 'robot_description', '-entity', 'hotel_robot', '-x', '0.0', '-y', '0.0', '-z', '0.05'],
        output='screen'
    )

    # 4. EKF Sensor Fusion Node
    node_ekf = Node(
        package='robot_localization',
        executable='ekf_node',
        name='ekf_filter_node',
        output='screen',
        parameters=[ekf_params_file, {'use_sim_time': use_sim_time}]
    )

    # 5. Door AprilTag Perception Node
    node_apriltag = Node(
        package='hotel_robot_perception',
        executable='door_apriltag_detector',
        output='screen',
        parameters=[{'use_sim_time': use_sim_time, 'image_topic': '/front_camera/image_raw', 'camera_info_topic': '/front_camera/camera_info', 'registry_file': LaunchConfiguration('registry_file')}]
    )

    # 7. Nav2 Stack Bringup
    # Report-aligned default: Cartographer; alternatives mutually exclusive.
    launch_slam = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(pkg_navigation, 'launch', 'mapping_or_localization.launch.py')),
        launch_arguments={'use_sim_time': use_sim_time,
                          'mapping_mode': LaunchConfiguration('mapping_mode'),
                          'map': LaunchConfiguration('map')}.items()
    )

    launch_nav2 = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_nav2, 'launch', 'navigation_launch.py')
        ),
        launch_arguments={
            'use_sim_time': use_sim_time,
            'params_file': nav2_params_file,
            'autostart': 'true'
        }.items()
    )

    node_task_manager = Node(
        package='hotel_robot_delivery', executable='delivery_task_manager', output='screen',
        condition=IfCondition(LaunchConfiguration('enable_demo_tasks')),
        parameters=[{'use_sim_time': use_sim_time, 'simulation_only': True,
                     'registry_file': LaunchConfiguration('registry_file'),
                     'enable_navigation_deadline': ParameterValue(LaunchConfiguration('enable_navigation_deadline'), value_type=bool)}],
    )

    node_voice_bridge = Node(
        package='vapi_llm_interface', executable='vapi_ros_bridge_node', output='screen',
        condition=IfCondition(LaunchConfiguration('enable_voice')),
        parameters=[{'use_sim_time': use_sim_time,
                     'allow_submission': ParameterValue(LaunchConfiguration('enable_demo_tasks'), value_type=bool),
                     'registry_file': LaunchConfiguration('registry_file'),
                     'webhook_port': ParameterValue(LaunchConfiguration('voice_port'), value_type=int),
                     'ollama_model': LaunchConfiguration('ollama_model'),
                     'enable_guest_app': ParameterValue(LaunchConfiguration('enable_guest_app'), value_type=bool),
                     'guest_app_port': ParameterValue(LaunchConfiguration('guest_app_port'), value_type=int)}],
    )

    return LaunchDescription([
        DeclareLaunchArgument('enable_voice', default_value='false'),
        DeclareLaunchArgument('enable_guest_app', default_value='false'),
        DeclareLaunchArgument('guest_app_port', default_value='8081'),
        DeclareLaunchArgument('voice_port', default_value='8080'),
        DeclareLaunchArgument('ollama_model', default_value='tinyllama'),
        DeclareLaunchArgument('enable_demo_tasks', default_value='false'),
        DeclareLaunchArgument('enable_sim_guard', default_value='false', choices=['true', 'false']),
        DeclareLaunchArgument('enable_navigation_deadline', default_value='false', choices=['true', 'false']),
        DeclareLaunchArgument('world', default_value=default_world_file),
        DeclareLaunchArgument('mapping_mode', default_value='cartographer', choices=['cartographer', 'slam_toolbox', 'localization']),
        DeclareLaunchArgument('map', default_value=''),
        DeclareLaunchArgument('registry_file', default_value=os.path.join(pkg_navigation, 'config', 'room_registry.example.json')),
        DeclareLaunchArgument('use_sim_time', default_value='true', description='Use Gazebo sim time'),
        DeclareLaunchArgument('gui', default_value='true', description='Start Gazebo client window'),
        launch_gazebo,
        node_robot_state_publisher,
        node_guarded_state_publisher,
        node_spawn_entity,
        node_ekf,
        node_apriltag,
        node_task_manager,
        node_voice_bridge,
        launch_slam,
        Node(package='hotel_robot_hardware', executable='simulation_velocity_guard',
             output='screen', condition=IfCondition(enable_sim_guard),
             parameters=[{'use_sim_time': use_sim_time}],
             on_exit=[Shutdown(reason='Simulation velocity guard exited')]),
        launch_nav2
    ])
