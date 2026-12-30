from setuptools import setup
import os
from glob import glob

package_name = 'hotel_robot_hardware'

setup(
    name=package_name,
    version='1.0.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Hotel Robot Team',
    maintainer_email='dev@hotelrobot.com',
    description='ESP32 serial sensor bridge and optional four-motor hardware integration',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'esp32_sensor_bridge = hotel_robot_hardware.esp32_sensor_bridge:main',
            'simulation_velocity_guard = hotel_robot_hardware.simulation_velocity_guard:main',
            'scan_odometry = hotel_robot_hardware.scan_odometry:main',
            'four_motor_driver = hotel_robot_hardware.four_motor_driver:main',
            'motor_encoder_driver_node = hotel_robot_hardware.motor_encoder_driver_node:main',
            'ultrasonic_driver_node = hotel_robot_hardware.ultrasonic_driver_node:main',
            'mpu6050_imu_node = hotel_robot_hardware.mpu6050_imu_node:main',
        ],
    },
)
