// Starts React with the client's mockup styles (styles/norc.css) and our small additions (styles/app.css).

import React from 'react';
import ReactDOM from 'react-dom/client';
import './styles/norc.css';
import './styles/app.css';
import App from './App';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
