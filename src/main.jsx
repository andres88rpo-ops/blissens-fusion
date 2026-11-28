/* ==================================================================
 * PUNTO DE ARRANQUE DE LA PANTALLA.
 * Es lo primero que se ejecuta en el navegador: carga los estilos (.css) y "pinta" el componente <App />
 * dentro del <div id="root"> que está en index.html. BrowserRouter permite tener varias páginas
 * (/citas, /agenda, /pacientes…) sin recargar el navegador.
 * ================================================================== */
import React from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App.jsx'
import './styles.css'
import './linea-y-responsive.css'
import './desplegables.css'
import './v3.css'
import './v4.css'
import './v5.css'
import './v6.css'
import './v7.css'
import './v8.css'
import './v9.css'
import './v10.css'
import './v11.css'
import './v12.css'

createRoot(document.getElementById('root')).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>
)
