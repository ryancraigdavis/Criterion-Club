import { describe, expect, it } from 'vitest'
import { applyTheme, type InviteTheme, THEME_ROLES, themeVars } from './inviteTheme'

const THEME: InviteTheme = Object.fromEntries(
  THEME_ROLES.map((role, at) => [role, `#${String(at).padStart(2, '0')}aabb`]),
)

const without = (role: string): InviteTheme =>
  Object.fromEntries(Object.entries(THEME).filter(([name]) => name !== role))

function fakeRoot() {
  const set = new Map<string, string>()
  const style = {
    setProperty: (name: string, value: string) => set.set(name, value),
    removeProperty: (name: string) => set.delete(name),
  }
  return { set, style }
}

describe('themeVars', () => {
  it('turns every role into a custom property', () => {
    const vars = themeVars(THEME)
    expect(THEME_ROLES.map((role) => vars[`--${role}`])).toEqual(
      THEME_ROLES.map((role) => THEME[role]),
    )
  })

  it('derives what the roles alone do not carry', () => {
    const vars = themeVars(THEME)
    expect(vars['--accent-soft']).toBe(`color-mix(in srgb, ${THEME.accent} 12%, transparent)`)
    expect(vars['--danger-soft']).toBe(`color-mix(in srgb, ${THEME.danger} 12%, transparent)`)
    expect(vars['--focus-ring']).toBe(`0 0 0 2px ${THEME.ground}, 0 0 0 4px ${THEME.highlight}`)
    expect(vars['color-scheme']).toBe('dark')
  })

  it.each([
    ['no theme, for a screening without a poster', null],
    ['an empty theme', {}],
    ['a missing role', without('on-accent')],
    ['a colour that is not a plain hex', { ...THEME, ground: 'red' }],
    ['something trying to be CSS', { ...THEME, text: '#fff; background: url(x)' }],
    ['upper-case hex the server never sends', { ...THEME, accent: '#AABBCC' }],
  ] as const)('applies nothing for %s', (_name, theme) => {
    expect(themeVars(theme)).toEqual({})
  })

  it('ignores roles it does not know', () => {
    const vars = themeVars({ ...THEME, surprise: '#123456' })
    expect(vars['--surprise']).toBeUndefined()
  })
})

describe('applyTheme', () => {
  it('sets the properties and takes exactly those away again', () => {
    const root = fakeRoot()
    root.set.set('--kept', 'yes')
    const undo = applyTheme(root, themeVars(THEME))
    expect(root.set.get('--ground')).toBe(THEME.ground)
    expect(root.set.get('color-scheme')).toBe('dark')
    undo()
    expect([...root.set.entries()]).toEqual([['--kept', 'yes']])
  })

  it('does nothing without a theme', () => {
    const root = fakeRoot()
    applyTheme(root, themeVars(null))()
    expect(root.set.size).toBe(0)
  })
})
