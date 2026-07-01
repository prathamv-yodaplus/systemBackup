import React from 'react';

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger';
type Size    = 'sm' | 'md';

const variantStyles: Record<Variant, string> = {
  primary:   'bg-brand-green text-white hover:bg-brand-green-dark',
  secondary: 'bg-white text-brand-green border border-brand-green hover:bg-brand-green-light',
  ghost:     'bg-transparent text-brand-muted hover:bg-gray-100',
  danger:    'bg-brand-red text-white hover:bg-brand-red-dark',
};

const sizeStyles: Record<Size, string> = {
  sm: 'px-3 py-1.5 text-xs',
  md: 'px-5 py-2.5 text-sm',
};

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  icon?: React.ReactNode;
}

const Button: React.FC<ButtonProps> = ({ children, variant = 'primary', size = 'md', icon, className = '', ...props }) => (
  <button
    className={`inline-flex items-center justify-center gap-2 font-semibold rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed ${variantStyles[variant]} ${sizeStyles[size]} ${className}`}
    {...props}
  >
    {icon && <span className="shrink-0">{icon}</span>}
    {children}
  </button>
);

export default Button;
