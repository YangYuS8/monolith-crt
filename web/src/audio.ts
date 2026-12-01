export type Pattern = 'wave' | 'xy'
export function synthetic(
  x: Float32Array,
  y: Float32Array,
  phase: number,
  scale: number,
  pattern: Pattern,
) {
  for (let i = 0; i < x.length; i++) {
    const t = (i / (x.length - 1)) * Math.PI * 6 * scale
    x[i] =
      pattern === 'xy'
        ? Math.sin(t * 2 + phase)
        : 0.7 * Math.sin(t + phase) + 0.25 * Math.sin(2.5 * t - phase)
    y[i] =
      pattern === 'xy'
        ? Math.sin(t * 3)
        : 0.65 * Math.sin(1.5 * t - phase) + 0.27 * Math.cos(3 * t + phase)
  }
}

export class AudioBench {
  private context?: AudioContext
  private analyser?: AnalyserNode
  private source?: MediaStreamAudioSourceNode
  private stream?: MediaStream
  private request = 0
  private disposed = false
  private noise?: AudioBuffer
  private samples = new Float32Array(2048)
  mic: 'off' | 'pending' | 'live' | 'fallback' = 'off'
  pattern: Pattern = 'wave'
  muted = false
  onChange = () => {}
  private async start() {
    if (this.disposed) throw new Error('Closed')
    const ctx = (this.context ??= new AudioContext())
    if (ctx.state === 'suspended') await ctx.resume()
    return ctx
  }
  stopMic() {
    this.request++
    this.source?.disconnect()
    this.analyser?.disconnect()
    this.stream?.getTracks().forEach((track) => {
      track.onended = null
      track.stop()
    })
    this.stream = this.source = this.analyser = undefined
    this.mic = 'off'
    this.onChange()
  }
  async microphone() {
    this.stopMic()
    const id = this.request
    this.mic = 'pending'
    this.onChange()
    try {
      if (!navigator.mediaDevices?.getUserMedia)
        throw new Error('Microphone unavailable')
      const ctx = await this.start()
      if (this.request !== id) return
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: false, noiseSuppression: false },
      })
      if (this.request !== id) {
        stream.getTracks().forEach((t) => t.stop())
        return
      }
      this.stream = stream
      this.analyser = ctx.createAnalyser()
      this.analyser.fftSize = this.samples.length
      this.source = ctx.createMediaStreamSource(stream)
      this.source.connect(this.analyser)
      for (const track of stream.getAudioTracks())
        track.onended = () => this.fallback()
      this.mic = 'live'
    } catch {
      if (this.request !== id) return
      this.fallback()
    }
    this.onChange()
  }
  private fallback() {
    this.stopMic()
    this.mic = 'fallback'
    this.onChange()
  }
  trace(
    x: Float32Array,
    y: Float32Array,
    phase: number,
    scale: number,
    pattern: Pattern,
  ) {
    if (!this.analyser) {
      synthetic(x, y, phase, scale, pattern)
      return
    }
    this.analyser.getFloatTimeDomainData(this.samples)
    for (let i = 0; i < x.length; i++) {
      const j = Math.floor(i * scale * 2)
      x[i] = this.samples[j]
      y[i] = this.samples[j + 13] // Delayed Y channel for mono microphones.
    }
  }
  async effect(kind: 'press' | 'detent' | 'slide') {
    if (this.muted) return
    try {
      const ctx = await this.start()
      if (this.muted || this.disposed) return
      if (!this.noise) {
        this.noise = ctx.createBuffer(
          1,
          Math.ceil(ctx.sampleRate * 0.09),
          ctx.sampleRate,
        )
        const samples = this.noise.getChannelData(0)
        for (let i = 0; i < samples.length; i++)
          samples[i] = Math.random() * 2 - 1
      }
      const src = ctx.createBufferSource(),
        filter = ctx.createBiquadFilter(),
        gain = ctx.createGain()
      const t = ctx.currentTime
      const duration =
        kind === 'detent' ? 0.018 : kind === 'slide' ? 0.075 : 0.042
      src.buffer = this.noise
      filter.type = 'bandpass'
      filter.frequency.value =
        kind === 'slide' ? 950 : kind === 'press' ? 2300 : 4100
      gain.gain.setValueAtTime(0.22, t)
      gain.gain.exponentialRampToValueAtTime(0.005, t + duration * 0.45)
      gain.gain.setValueAtTime(
        kind === 'slide' ? 0.24 : 0.095,
        t + duration * 0.54,
      )
      gain.gain.exponentialRampToValueAtTime(0.001, t + duration)
      src.connect(filter).connect(gain).connect(ctx.destination)
      src.onended = () => {
        src.disconnect()
        filter.disconnect()
        gain.disconnect()
      }
      src.start(t, 0, duration)
    } catch {
      /* Audio is optional when the browser has no output device. */
    }
  }
  dispose() {
    this.disposed = true
    this.stopMic()
    void this.context?.close().catch(() => {})
  }
}
