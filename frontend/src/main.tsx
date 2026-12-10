import React from 'react';
import { createRoot } from 'react-dom/client';
import { MotionConfig } from 'framer-motion';
import { TooltipProvider } from '@/components/ui/tooltip';
import { AuthGate } from './auth';
import App from './App';
import '@fontsource-variable/inter';
import './styles.css';
import './research-workspace.css';

createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <MotionConfig reducedMotion="user">
      <TooltipProvider delayDuration={250}><AuthGate><App/></AuthGate></TooltipProvider>
    </MotionConfig>
  </React.StrictMode>,
);
