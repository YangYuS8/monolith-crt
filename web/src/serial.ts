import { encode, LineReader, type Frame } from './protocol'

interface Port {
  open(options: {
    baudRate: number
    dataBits: 8
    stopBits: 1
    parity: 'none'
  }): Promise<void>
  close(): Promise<void>
  readable: ReadableStream<Uint8Array> | null
  writable: WritableStream<Uint8Array> | null
}
export interface SerialAPI {
  requestPort(): Promise<Port>
}
export type Link = 'offline' | 'opening' | 'open' | 'closing'
export class SerialBench {
  state: Link = 'offline'
  private port?: Port
  private reader?: ReadableStreamDefaultReader<Uint8Array>
  private writer?: WritableStreamDefaultWriter<Uint8Array>
  private pumping?: Promise<void>
  private closing?: Promise<void>
  private generation = 0
  constructor(
    readonly api: SerialAPI | undefined,
    readonly receive: (f: Frame) => void,
    readonly log: (dir: string, message: string) => void,
    readonly changed: () => void,
  ) {}

  async connect() {
    if (!this.api || this.state !== 'offline') return
    const generation = ++this.generation
    this.state = 'opening'
    this.changed()
    let candidate: Port | undefined
    try {
      candidate = await this.api.requestPort()
      if (generation !== this.generation) return
      await candidate.open({
        baudRate: 115200,
        dataBits: 8,
        stopBits: 1,
        parity: 'none',
      })
      if (generation !== this.generation) {
        await candidate.close()
        return
      }
      this.port = candidate
      if (!candidate.readable || !candidate.writable)
        throw new Error('串口数据流不可用')
      this.reader = candidate.readable.getReader()
      this.writer = candidate.writable.getWriter()
      this.state = 'open'
      this.changed()
      this.pumping = this.pump(this.reader)
      void this.pumping.then(() => {
        if (this.generation === generation) void this.disconnect()
      })
    } catch (error) {
      if (generation !== this.generation) return
      this.log('USB', error instanceof Error ? error.message : String(error))
      await this.disconnect()
    }
  }
  private async pump(reader: ReadableStreamDefaultReader<Uint8Array>) {
    const lines = new LineReader()
    try {
      while (this.state === 'open') {
        const chunk = await reader.read()
        if (chunk.done || this.state !== 'open') break
        lines.feed(
          chunk.value,
          (frame, line) => {
            this.log('RX', line)
            this.receive(frame)
          },
          () => this.log('RX', '已丢弃无效帧'),
        )
      }
    } catch (error) {
      if (this.state === 'open') this.log('USB', String(error))
    }
  }
  async send(frame: Frame) {
    const writer = this.writer
    if (!writer || this.state !== 'open') return false
    try {
      const bytes = encode(frame)
      await writer.write(bytes)
      if (this.writer !== writer || this.state !== 'open') return false
      this.log('TX', new TextDecoder().decode(bytes).trimEnd())
      return true
    } catch (error) {
      if (this.writer === writer && this.state === 'open') {
        this.log('USB', String(error))
        await this.disconnect()
      }
      return false
    }
  }
  disconnect(): Promise<void> {
    if (this.state === 'offline') return Promise.resolve()
    if (this.closing) return this.closing
    this.generation++
    this.state = 'closing'
    this.changed()
    this.closing = this.close()
    return this.closing
  }
  private async close() {
    try {
      await Promise.allSettled([this.reader?.cancel(), this.writer?.abort()])
      await this.pumping
      this.reader?.releaseLock()
      this.writer?.releaseLock()
      await this.port?.close()
    } catch (error) {
      this.log('USB', String(error))
    } finally {
      this.port =
        this.reader =
        this.writer =
        this.pumping =
        this.closing =
          undefined
      this.state = 'offline'
      this.changed()
    }
  }
}
