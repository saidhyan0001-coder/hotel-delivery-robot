from setuptools import setup

setup(
    name='hotel_robot_delivery', version='0.1.0', packages=['hotel_robot_delivery'],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/hotel_robot_delivery']),
        ('share/hotel_robot_delivery', ['package.xml']),
    ],
    install_requires=['setuptools'], zip_safe=True,
    maintainer='Hotel Robot Team', maintainer_email='dev@hotelrobot.com',
    description='Experimental validated hotel delivery workflow',
    license='Apache-2.0',
    entry_points={'console_scripts': [
        'delivery_task_manager = hotel_robot_delivery.task_node:main',
        'interpret_request = hotel_robot_delivery.local_intent:main',
    ]},
)
