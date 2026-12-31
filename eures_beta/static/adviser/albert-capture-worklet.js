/* Capture short mono PCM blocks. The associated output is muted. */
class AlbertLabCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.buffer = new Float32Array(1024);
    this.offset = 0;
  }
  process(inputs) {
    const source = inputs[0] && inputs[0][0];
    if (!source) return true;
    for (const sample of source) {
      this.buffer[this.offset++] = sample;
      if (this.offset === this.buffer.length) {
        this.port.postMessage(this.buffer, [this.buffer.buffer]);
        this.buffer = new Float32Array(1024);
        this.offset = 0;
      }
    }
    return true;
  }
}
registerProcessor('albert-lab-capture', AlbertLabCapture);
