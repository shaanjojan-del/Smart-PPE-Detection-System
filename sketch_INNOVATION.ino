
/*
  SMART PPE DETECTION SYSTEM
  YOLO + ESP32

  PPE required:
  1. Mask
  2. Gloves
  3. Reflective Vest

  Green LED  = PPE OK
  Red LED    = PPE missing / alert
  Buzzer     = PPE alert

  Communication: USB Serial
  Baud rate: 115200
*/

const int GREEN_LED = 25;
const int RED_LED   = 26;
const int BUZZER    = 27;  // Active buzzer

String cmd = "";

void setOutputs(bool green, bool red, bool buzzer) {
  digitalWrite(GREEN_LED, green ? HIGH : LOW);
  digitalWrite(RED_LED, red ? HIGH : LOW);
  digitalWrite(BUZZER, buzzer ? HIGH : LOW);
}

void handleCommand(String c) {
  c.trim();

  if (c.length() == 0) {
    return;
  }

  if (c == "PPE_OK") {
    // All required PPE detected
    setOutputs(true, false, false);
  }
  else if (c == "PPE_ALERT") {
    // One or more required PPE items are missing
    setOutputs(false, true, true);
  }
  else if (c == "NO_HUMAN" || c == "RESET") {
    // No person detected or system reset
    setOutputs(false, false, false);
  }
  else {
    Serial.print("Unknown command: ");
    Serial.println(c);
    return;
  }

  Serial.print("Got: ");
  Serial.println(c);
}

void setup() {
  pinMode(GREEN_LED, OUTPUT);
  pinMode(RED_LED, OUTPUT);
  pinMode(BUZZER, OUTPUT);

  // Keep outputs OFF initially
  setOutputs(false, false, false);

  Serial.begin(115200);
  cmd.reserve(32);

  // Startup hardware self-test
  setOutputs(true, false, false);
  delay(300);

  setOutputs(false, true, false);
  delay(300);

  setOutputs(false, false, true);
  delay(150);

  setOutputs(false, false, false);

  Serial.println("ESP32 PPE System Ready");
}

void loop() {
  while (Serial.available() > 0) {
    char c = Serial.read();

    if (c == '\n') {
      handleCommand(cmd);
      cmd = "";
    }
    else if (c != '\r') {
      if (cmd.length() < 100) {
        cmd += c;
      }
    }
  }
}
