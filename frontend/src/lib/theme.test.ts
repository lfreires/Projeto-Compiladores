import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const css = readFileSync(new URL('../index.css', import.meta.url), 'utf8')
function luminance(hex: string) {
  const [r, g, b] = hex.match(/[a-f\d]{2}/gi)!.map((channel) => {
    const value = parseInt(channel, 16) / 255
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4
  })
  return r * 0.2126 + g * 0.7152 + b * 0.0722
}

describe.each([':root', '.dark'])('contraste dos tokens em %s', (selector) => {
  const block = css.slice(css.indexOf(`${selector} {`)).split('}')[0]
  const tokens = Object.fromEntries(
    [...block.matchAll(/--([\w-]+):\s*(#[a-f\d]{6})/gi)].map((match) => [match[1], match[2]]),
  )
  it.each([
    ['foreground', 'background'],
    ['foreground', 'card'],
    ['muted-foreground', 'card'],
    ['muted-foreground', 'muted'],
    ['primary', 'background'],
    ['primary-foreground', 'primary'],
    ['ok', 'ok-bg'],
    ['alarm', 'alarm-bg'],
    ['warning', 'warning-bg'],
    ['neutral', 'neutral-bg'],
    ['test', 'test-bg'],
  ])('texto %s sobre %s atende AA (4,5:1)', (foreground, background) => {
    const a = luminance(tokens[foreground])
    const b = luminance(tokens[background])
    expect((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)).toBeGreaterThanOrEqual(4.5)
  })
})
