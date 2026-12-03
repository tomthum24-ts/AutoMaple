using System.Windows.Forms;

namespace AutoGame
{
    public class KeyAction
    {
        public int Step { get; set; }
        public Keys Key { get; set; }           // Phím nhấn
        public bool IsKeyDown { get; set; }     // true: nhấn xuống, false: thả ra
        public int DelayMs { get; set; }        // Khoảng cách thời gian (ms) so với hành động trước
        public string Command { get; set; } = string.Empty; // Mã lệnh gửi tới Arduino (ví dụ: LEFT_DOWN, W_UP, ...)
        public int? MapX { get; set; }          // Tọa độ X trên bản đồ minimap
        public int? MapY { get; set; }          // Tọa độ Y trên bản đồ minimap
        public string? Note { get; set; }       // Ghi chú hành động (Leo thang, Nhảy tụt bục, Đánh quái)
    }
}
