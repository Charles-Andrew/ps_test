// src/App.jsx

import { Routes, Route } from 'react-router-dom';
import Navbar from './components/Navbar';
import Home from './pages/Home';
import AiDocFiller from './pages/AiDocFiller';

function App() {
  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900">
      <Navbar />
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/ai-doc-filler" element={<AiDocFiller />} />
      </Routes>
    </div>
  );
}

export default App;
