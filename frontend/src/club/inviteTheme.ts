export type InviteTheme = Record<string, string>

// Every role the page reads. A theme is applied whole or not at all: the server checks the contrast
// of the full set, so a partial one would pair its colours with the stock light ones.
export const THEME_ROLES = [
  'ground',
  'surface',
  'surface-raised',
  'sunken',
  'line',
  'line-strong',
  'line-faint',
  'field-border',
  'text',
  'text-muted',
  'text-faint',
  'label',
  'accent',
  'accent-hover',
  'on-accent',
  'highlight',
  'on-highlight',
  'danger',
  'danger-text',
] as const

const HEX = /^#[0-9a-f]{6}$/
const SOFT = 12

function soft(colour: string): string {
  return `color-mix(in srgb, ${colour} ${SOFT}%, transparent)`
}

function derived(theme: InviteTheme): Record<string, string> {
  return {
    '--accent-soft': soft(theme.accent ?? ''),
    '--danger-soft': soft(theme.danger ?? ''),
    '--focus-ring': `0 0 0 2px ${theme.ground}, 0 0 0 4px ${theme.highlight}`,
    'color-scheme': 'dark',
  }
}

export function themeVars(theme: InviteTheme | null): Record<string, string> {
  const held = theme ?? {}
  const whole = THEME_ROLES.every((role) => HEX.test(held[role] ?? ''))
  const roles = Object.fromEntries(THEME_ROLES.map((role) => [`--${role}`, held[role] ?? '']))
  return whole ? { ...roles, ...derived(held) } : {}
}

interface Styled {
  style: {
    setProperty: (name: string, value: string) => void
    removeProperty: (name: string) => unknown
  }
}

export function applyTheme(target: Styled, vars: Record<string, string>): () => void {
  for (const [name, value] of Object.entries(vars)) {
    target.style.setProperty(name, value)
  }
  return () => {
    for (const name of Object.keys(vars)) {
      target.style.removeProperty(name)
    }
  }
}
