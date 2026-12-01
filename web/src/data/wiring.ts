export const board = 'esp32s3_board'
export const modules = {
  spi: 'st7789_display_1_54',
  encoder: 'ec11_encoder',
  toggle: 'mts102_toggle',
  keys: 'tact_switches_2x',
  led: 'ws2812_backlight',
} as const
export type Bus = keyof typeof modules
export type Filter = 'all' | 'spi' | 'encoder' | 'controls' | 'led' | 'rails'
type ColorGroup = Bus | 'power' | 'ground'
export const palette = {
  spi: '#E59A1A',
  encoder: '#26B7D9',
  toggle: '#26B7D9',
  keys: '#26B7D9',
  led: '#2CC98F',
  power: '#E04A2B',
  ground: '#6B7280',
  mute: '#FF4D2E',
}
export const ledNote =
  'GPIO15 → 74AHCT1G125 A，Y 经 330 Ω 接 DIN。转换器接 5 V，OE 接地，VCC 与 GND 间接 100 nF。灯板 5V 与 GND 间并联 100 µF（≥6.3 V），负极接地。'

// Assembly coordinates in CAD millimetres (X right, Y rear, Z up).
export type Point = [number, number, number]
const header = (slot: number, upper = true): Point => [
  20 + (slot - 5.5) * 2.54,
  11.3,
  28 + (upper ? 1 : -1) * 11.65,
]
// electronics.py models two unnumbered 12-position rows. Use distinct illustrative
// signal slots and common rail taps; preserve the authored 3V/G legends.
const pins = {
  GPIO4: header(0),
  GPIO5: header(1),
  GPIO6: header(2),
  GPIO7: header(3),
  GPIO8: header(5, false),
  GPIO9: header(6, false),
  GPIO10: header(7, false),
  GPIO11: header(8, false),
  GPIO12: header(9, false),
  GPIO13: header(4),
  GPIO14: header(5),
  GPIO15: header(7),
  '3V3': header(0, false),
  G: header(10, false),
  'VBUS 5V': header(9),
}
const tft = (i: number): Point => [63.8 + (i - 3.5) * 2.54, 10.4, 8]
export interface Wire {
  bus: Bus
  terminal: string
  pin: keyof typeof pins
  purpose: string
  contact: Point
  header: Point
  group: ColorGroup
}
function wire(
  bus: Bus,
  terminal: string,
  pin: Wire['pin'],
  purpose: string,
  contact: Point,
): Wire {
  const group =
    pin === 'G' ? 'ground' : pin === '3V3' || pin === 'VBUS 5V' ? 'power' : bus
  return { bus, terminal, pin, purpose, contact, header: pins[pin], group }
}

export const wires = [
  wire('spi', 'GND', 'G', '共地', tft(0)),
  wire('spi', 'VCC', '3V3', '3.3 V 供电', tft(1)),
  wire('spi', 'SCL / SCK', 'GPIO12', 'SPI 时钟', tft(2)),
  wire('spi', 'SDA / MOSI', 'GPIO11', 'SPI 数据', tft(3)),
  wire('spi', 'RES / RST', 'GPIO8', '屏复位', tft(4)),
  wire('spi', 'DC / A0', 'GPIO9', '命令 / 数据', tft(5)),
  wire('spi', 'CS', 'GPIO10', '片选', tft(6)),
  wire('spi', 'BL / BLK', '3V3', '限流模块背光', tft(7)),
  // On the CAD reference the EC11 back, key PCB underside and LED rear face
  // are continuous surfaces. Land schematic solder contacts on those faces.
  wire('encoder', 'EC11 A', 'GPIO4', '正交 A 相', [80.15, 12, 25.5]),
  wire('encoder', 'EC11 COM', 'G', '旋转公共端', [80.15, 12, 28]),
  wire('encoder', 'EC11 B', 'GPIO5', '正交 B 相', [80.15, 12, 30.5]),
  wire('encoder', 'EC11 SW', 'GPIO6', '按压换页', [80.15, 4, 25.5]),
  wire('encoder', 'EC11 SW-G', 'G', '按压公共端', [80.15, 4, 30.5]),
  wire('toggle', '中脚 COM', 'GPIO7', '静音逻辑输入', [56, 16.2, 40.6]),
  wire('toggle', '外脚', 'G', '另一外脚绝缘', [52.7, 16.2, 40.6]),
  wire(
    'keys',
    'Key1 横纹键',
    'GPIO13',
    '短按冻结 / 长按重置增益',
    [69.3, 18.5, 47.4],
  ),
  wire(
    'keys',
    'Key2 点阵键',
    'GPIO14',
    '短按切时基 / 长按调亮度',
    [81.3, 18.5, 47.4],
  ),
  wire('keys', '双键公共端', 'G', '共地', [74.3, 18.5, 47.4]),
  wire('led', 'DIN', 'GPIO15', '电平转换后驱动', [27, 17.8, 39]),
  wire('led', '5V', 'VBUS 5V', 'USB 供电', [24.5, 17.8, 39]),
  wire('led', 'GND', 'G', '共地', [29.5, 17.8, 39]),
]

export function matches(w: Wire, filter: Filter) {
  if (filter === 'all') return true
  if (filter === 'rails') return w.group === 'power' || w.group === 'ground'
  if (filter === 'controls') return w.bus === 'keys' || w.bus === 'toggle'
  return w.bus === filter
}
