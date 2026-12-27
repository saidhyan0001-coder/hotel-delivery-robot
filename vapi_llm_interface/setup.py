from setuptools import setup
from glob import glob

package_name = 'vapi_llm_interface'

setup(
    name=package_name,
    version='1.0.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/config', glob('config/*')),
        ('share/' + package_name + '/web', glob('web/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Hotel Robot Team',
    maintainer_email='dev@hotelrobot.com',
    description='Authenticated Vapi voice ordering and TinyLlama request validation',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'vapi_ros_bridge_node = vapi_llm_interface.vapi_ros_bridge_node:main',
        ],
    },
)
