import { createContext, useContext, type ReactNode } from 'react';

interface ThemeContextValue {
  name: 'acip';
}

const ThemeContext = createContext<ThemeContextValue>({ name: 'acip' });

export function ThemeProvider({ children }: { children: ReactNode }) {
  return (
    <ThemeContext.Provider value={{ name: 'acip' }}>
      <div className="min-h-screen bg-brand-bg font-sans text-brand-text">
        {children}
      </div>
    </ThemeContext.Provider>
  );
}

export const useTheme = () => useContext(ThemeContext);
