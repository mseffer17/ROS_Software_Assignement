from setuptools import find_packages, setup

package_name = 'wheel_bench'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='xplore',
    maintainer_email='xplore@todo.todo',
    description='Test bench roue XRC 2026 (équipe Carotte)',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'motor_node = wheel_bench.motor_node:main',
            'teleop_key = wheel_bench.teleop_key:main',
            'fake_esp32 = wheel_bench.fake_esp32:main',
        ],
    },
)
