export const el = <T extends HTMLElement = HTMLElement>(id: string) =>
  document.getElementById(id) as T
export const pressed = (id: string, value: boolean) =>
  el(id).setAttribute('aria-pressed', String(value))
export const disable = (id: string, value: boolean) => {
  el<HTMLButtonElement>(id).disabled = value
}
