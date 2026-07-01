import React from 'react';
import { ThemeProvider } from './theme/ThemeProvider';
import OcrPage from './components/ocr/OcrPage';

const App: React.FC = () => (
  <ThemeProvider>
    <OcrPage />
  </ThemeProvider>
);

export default App;
