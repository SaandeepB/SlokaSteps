import type { ButtonHTMLAttributes, ReactNode, Ref } from 'react'

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'success'
type ButtonSize = 'md' | 'lg'

/*
 * Chunky, tactile buttons: a solid "lip" underneath (box-shadow) that the
 * button presses into. Disabled buttons lose the lip so they read as flat.
 */
const variantClasses: Record<ButtonVariant, string> = {
  primary:
    'bg-teal-600 text-white shadow-[0_4px_0_0_var(--color-teal-800)] enabled:hover:bg-teal-500 enabled:active:translate-y-[3px] enabled:active:shadow-[0_1px_0_0_var(--color-teal-800)]',
  secondary:
    'bg-white text-teal-800 border-2 border-cream-300 shadow-[0_4px_0_0_var(--color-cream-300)] enabled:hover:bg-cream-50 enabled:active:translate-y-[3px] enabled:active:shadow-[0_1px_0_0_var(--color-cream-300)]',
  ghost: 'bg-transparent text-teal-700 enabled:hover:bg-teal-100',
  success:
    'bg-leaf-600 text-white shadow-[0_4px_0_0_#1b561a] enabled:hover:bg-leaf-700 enabled:active:translate-y-[3px] enabled:active:shadow-[0_1px_0_0_#1b561a]',
  danger:
    'bg-white text-lotus-700 border-2 border-lotus-300 shadow-[0_4px_0_0_var(--color-lotus-300)] enabled:hover:bg-lotus-100 enabled:active:translate-y-[3px] enabled:active:shadow-[0_1px_0_0_var(--color-lotus-300)]',
}

const sizeClasses: Record<ButtonSize, string> = {
  md: 'min-h-11 px-4 py-2 text-base',
  lg: 'min-h-13 px-6 py-3 text-lg',
}

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
  size?: ButtonSize
  children: ReactNode
  ref?: Ref<HTMLButtonElement>
}

export function Button({
  variant = 'primary',
  size = 'md',
  className = '',
  type = 'button',
  children,
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-2 rounded-2xl font-bold tracking-wide transition-[transform,background-color,box-shadow] duration-100 disabled:cursor-not-allowed disabled:translate-y-[3px] disabled:border-transparent disabled:bg-cream-200 disabled:text-ink-500 disabled:shadow-none ${variantClasses[variant]} ${sizeClasses[size]} ${className}`}
      {...rest}
    >
      {children}
    </button>
  )
}
