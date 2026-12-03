#include <Keyboard.h>

String inputString = "";

void setup() {
  Serial.begin(9600);
  
  // Chờ Serial kết nối (tối đa 3 giây)
  unsigned long startMillis = millis();
  while (!Serial && (millis() - startMillis < 3000));

  Keyboard.begin();
  Serial.println("Ready.");
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      handleInput(inputString);
      inputString = "";
    } else if (c != '\r') {
      inputString += c;
    }
  }
}

// ==========================
// HANDLE INPUT
// ==========================

void handleInput(String cmd) {
  cmd.trim();
  cmd.toUpperCase();

  if (cmd.length() == 0) return;

  handleCommand(cmd);

  Serial.print("OK: ");
  Serial.println(cmd);
}

// Chuyển chuỗi tên phím sang mã Keyboard.h
uint8_t getKeyCode(String k) {
  if (k == "LEFT")  return KEY_LEFT_ARROW;
  if (k == "RIGHT") return KEY_RIGHT_ARROW;
  if (k == "UP")    return KEY_UP_ARROW;
  if (k == "DOWN")  return KEY_DOWN_ARROW;

  if (k == "SPACE") return ' ';
  if (k == "ENTER") return KEY_RETURN;
  if (k == "ESC")   return KEY_ESC;
  if (k == "TAB")   return KEY_TAB;
  if (k == "LSHIFT" || k == "SHIFT") return KEY_LEFT_SHIFT;
  if (k == "LCTRL"  || k == "CTRL")  return KEY_LEFT_CTRL;
  if (k == "LALT"   || k == "ALT")   return KEY_LEFT_ALT;

  // F1 - F12
  if (k.startsWith("F") && k.length() <= 3) {
    int f = k.substring(1).toInt();
    if (f >= 1 && f <= 12) {
      return KEY_F1 + (f - 1);
    }
  }

  // Ký tự đơn (chuyển về chữ thường để tránh bị tự ép phím Shift)
  if (k.length() == 1) {
    char ch = k.charAt(0);
    return (uint8_t)tolower(ch);
  }

  return 0;
}

void handleCommand(String cmd) {
  // 1. Nhả toàn bộ phím an toàn
  if (cmd == "RELEASE_ALL") {
    Keyboard.releaseAll();
    return;
  }

  // 2. Các lệnh Jump đặc thù của MapleStory
  if (cmd == "JUMP_LEFT" || cmd == "JUMP_LEFT_SUNG")   { jumpWithKey(KEY_LEFT_ARROW);  return; }
  if (cmd == "JUMP_RIGHT" || cmd == "JUMP_RIGHT_SUNG") { jumpWithKey(KEY_RIGHT_ARROW); return; }
  if (cmd == "JUMP_UP")                                { jumpWithKey(KEY_UP_ARROW);    return; }
  if (cmd == "JUMP_DOWN")                              { jumpWithKey(KEY_DOWN_ARROW);  return; }

  // 3. Lệnh giữ phím (KeyDown) từ Record Macro: Ví dụ "LEFT_DOWN", "W_DOWN"
  if (cmd.endsWith("_DOWN")) {
    String keyName = cmd.substring(0, cmd.length() - 5);
    uint8_t code = getKeyCode(keyName);
    if (code != 0) Keyboard.press(code);
    return;
  }

  // 4. Lệnh nhả phím (KeyUp) từ Record Macro: Ví dụ "LEFT_UP", "W_UP"
  if (cmd.endsWith("_UP")) {
    String keyName = cmd.substring(0, cmd.length() - 3);
    uint8_t code = getKeyCode(keyName);
    if (code != 0) Keyboard.release(code);
    return;
  }

  // 5. Nhấn phím đơn thông thường (Quick tap)
  uint8_t code = getKeyCode(cmd);
  if (code != 0) {
    pressQuick(code);
    return;
  }
}

// ==========================
// JUMP FUNCTION (MAPLE)
// Arrow + E
// ==========================

void jumpWithKey(uint8_t arrowKey) {
  Keyboard.press(arrowKey);
  delay(50);

  Keyboard.press('e');
  delay(50);
  Keyboard.release('e');

  delay(20);
  Keyboard.release(arrowKey);
}

// ==========================
// QUICK PRESS
// ==========================

void pressQuick(uint8_t k) {
  Keyboard.press(k);
  delay(65);
  Keyboard.release(k);
}
