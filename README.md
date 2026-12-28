# Smart-PPE-Detection-System
An AI-powered workplace safety monitoring system using YOLO, Python, OpenCV, and ESP32 to detect safety vests, gloves, and masks in real time. Integrates computer vision with embedded hardware through serial communication, activating LEDs and a buzzer based on PPE compliance to enable intelligent industrial safety monitoring.

 # 

Project Overview

Personal Protective Equipment plays a crucial role in preventing injuries in industries, construction sites, laboratories, and manufacturing environments. However, manually monitoring every individual for PPE compliance can be time-consuming and inconsistent.

The Smart PPE Detection System addresses this problem by automatically analyzing camera footage and identifying essential protective equipment.

The system currently focuses on three PPE categories:
- Safety vest
- Protective gloves
- Face mask
Based on the detection results, the system sends commands to an ESP32 microcontroller, which activates visual and audible indicators.

Detection Status| System Response
Required PPE detected--🟢 Green LED ON
Required PPE missing-- 🔴 Red LED ON + Buzzer activated
Reset / No active monitoring-- All indicators OFF

The project demonstrates how Artificial Intelligence can be integrated with physical electronic systems to create practical industrial safety solutions.

 # Key Features

- Real-time PPE detection using YOLO
- Camera-based monitoring through Python
- Custom-trained object detection model
- Detection of safety vest, gloves, and face mask
- Embedded hardware integration using ESP32
- USB serial communication between Python and ESP32
- Automatic visual safety indication
- Audible warning for PPE violations
- Configurable detection confidence and monitoring parameters
- Expandable architecture for industrial automation applications

 # Technologies Used

Technology-- Purpose
Python-- Main application and system logic
YOlo-- AI-based PPE object detection
Ultralytics-- Model training and inference
OpenCV-- Camera capture and image processing
PyTorch-- Deep learning model execution
ESP32-- Hardware control and embedded processing
Embedded C / Arduino-- Microcontroller programming
PySerial- Communication between Python and ESP32
Git & GitHub- Version control and project documentation


# System Architecture

       Camera/Video Input
                 │
                 ▼
        Python + OpenCV
                 │
                 ▼
       YOLO Object Detection
                 │
                 ▼
       PPE Detection Analysis
                 │
                 ▼
          Decision Logic
                 │
                 ▼
       USB Serial Communication
                 │
                 ▼
          ESP32 Controller
                 │
          ┌──────┴──────┐
          ▼             ▼
      Green LED     Red LED + Buzzer
       PPE OK         PPE Alert

The laptop handles the computationally intensive AI processing, while the ESP32 receives the final decision and controls the physical output devices.

This distributed architecture avoids the limitations of running a large YOLO model directly on a microcontroller.

# How the System Works

1. Video Acquisition

The camera continuously captures images of the monitoring environment. Python accesses the video feed using OpenCV and converts it into frames suitable for object detection.

2. AI-Based PPE Detection

Each selected frame is processed using a custom-trained YOLO model.

The model identifies the required PPE categories and returns information such as:

- Detected object class
- Confidence score
- Bounding-box coordinates

The application analyzes the detection results to determine PPE compliance.

3. Decision Making
The detection results are evaluated using predefined confidence and monitoring parameters.
Instead of relying entirely on a single prediction, the system can evaluate detections over a monitoring window to reduce unstable decisions caused by momentary changes in visibility.
The final output is classified into two main safety states:
PPE_OK — Required PPE detected
PPE_ALERT — Required PPE missing

4. Hardware Communication
Python transmits the final safety status to the ESP32 through USB serial communication.
The ESP32 reads the received command and activates the appropriate output devices.

5. Physical Safety Indication
When PPE compliance is detected, the green LED turns ON.
When a PPE violation is detected, the red LED and buzzer are activated to provide an immediate warning.
The RESET command turns all indicators OFF.


# Hardware Components

Component	Quantity	Function
ESP32 Development Board	1-	Embedded controller
Green LED	1	Safe-condition indicator
Red LED	1	PPE violation indicator
Active buzzer	1-	Audible warning
220–330 Ω resistors	2-	LED current limiting
Breadboard	1	-Circuit prototyping
Jumper wires	-As required	Electrical connections
USB data cable	1-	Power and serial communication
Camera	1	Video acquisition
Laptop / Computer	1	AI inference and system control

# Circuit Connections
ESP32 Pin Configuration
ESP32 Pin	Connected Component
GPIO 25	Green LED
GPIO 26	Red LED
GPIO 23	Buzzer control signal
GND	Common ground
LED Connections
Each LED is connected through an individual 220–330 Ω current-limiting resistor.
ESP32 GPIO → Resistor → LED anode
LED cathode → GND
Buzzer Connection
Buzzer control signal → GPIO 23
Buzzer ground → ESP32 GND
The buzzer driver must be compatible with the ESP32's 3.3 V logic output. Higher-current buzzers require a suitable transistor driver.

#Circuit Diagram
ESP32

GPIO 25 ──[330Ω]── GND--- Green LED

GPIO 26 ──[220–330Ω]── GND--- Red LED

GPIO 23 --Buzzer Driver / Signal
GND     -- Buzzer Ground

USB     -- Laptop

#Serial Communication Protocol

The Python application and ESP32 communicate using simple newline-terminated serial commands.
Command	Hardware Action
PPE_OK	Green LED ON, Red LED OFF, Buzzer OFF
PPE_ALERT	Green LED OFF, Red LED ON, Buzzer ON
RESET	All outputs OFF
The communication uses a baud rate of 9600.

# How I Built the Smart PPE Detection System

Step 1: Setting Up the Python Environment
I started by setting up the Python environment on my laptop. I installed OpenCV for accessing the camera and processing video frames, along with Ultralytics for implementing YOLO-based object detection.
I also installed the additional dependencies required for running the deep-learning model and communicating with external hardware.

Step 2: Understanding YOLO and Custom Object Detection
I explored how YOLO detects multiple objects within an image and generates bounding boxes, class labels, and confidence scores.
Instead of depending only on a general-purpose pretrained model, I worked toward developing a custom PPE detection model capable of identifying safety vests, gloves, and masks.

Step 3: Training the AI Model
I trained and experimented with the PPE detection model using my laptop's CPU rather than a dedicated GPU.
Throughout approximately 20 training runs, I worked on improving the model and understanding how training parameters and detection confidence affect its performance.
I used the trained model weights to perform custom PPE detection through the Ultralytics framework.

Step 4: Testing PPE Detection Using OpenCV
After training the model, I integrated it with OpenCV to access live camera footage.
Python captured video frames and passed them into the YOLO model for inference. The model then displayed detected PPE objects with bounding boxes, class names, and confidence values.
I tested the detection using actual protective equipment, including a reflective safety vest.

Step 5: Developing the Decision-Making Logic
Object detection alone was not enough to determine whether a safety condition should be considered acceptable or unsafe.
I developed additional Python logic to analyze the detected PPE classes and their confidence values.
I also implemented a six-second monitoring window to evaluate detections across multiple frames instead of relying entirely on a single prediction. This helped reduce unstable decisions caused by momentary detection changes.

Step 6: Generating Safety Commands
Once the Python program evaluated the detection results, it generated specific commands:
PPE_OK when the required PPE conditions were satisfied.
PPE_ALERT when the required PPE conditions were not satisfied.
RESET to turn off the indicators.
These commands allowed the AI application to communicate its decisions to external hardware.

Step 7: Integrating the Microcontroller
I then worked on connecting the Python application with a microcontroller through USB serial communication using the PySerial library.
The microcontroller received commands from the computer and controlled physical output devices, including a green LED, red LED, and active buzzer.
This was an important step because it transformed a software-based AI detection system into a physical embedded application.

Step 8: Troubleshooting Hardware Communication
During development, I faced challenges with serial communication between Python and the microcontroller.
I tested individual commands, checked COM ports, verified baud rates, and debugged the communication between the AI application and hardware.
This helped me understand that a command being generated by Python does not necessarily mean that the microcontroller has successfully received and executed it.

Step 9: Building the Physical Prototype
I connected the microcontroller, LEDs, resistors, and buzzer to create a physical safety-alert system.
The green LED represented an acceptable PPE condition, while the red LED and buzzer represented a safety violation.

Step 10: Final System Integration
Finally, I combined the individual components into one complete workflow:
Camera input → OpenCV → YOLO inference → PPE analysis → Python decision logic → Serial communication → Microcontroller → LEDs and buzzer.
Through this project, I gained practical experience in AI model training, computer vision, Python programming, embedded systems, serial communication, hardware interfacing, and end-to-end engineering system development
This lightweight communication protocol makes the system easy to debug, modify, and integrate with additional hardware in the future.
