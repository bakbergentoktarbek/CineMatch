import { Component, lazy, Suspense, useEffect } from 'react';
import type { ReactNode } from 'react';
import { Link, Route, Routes, useLocation } from 'react-router-dom';
import { Navbar } from './components/Navbar';
import { Skeleton } from './components/UI';
import { Protected } from './lib/auth';
import Home from './pages/Home';

const About = lazy(() => import('./pages/About'));
const Auth = lazy(() => import('./pages/Auth'));
const Discover = lazy(() => import('./pages/Discover'));
const MovieDetails = lazy(() => import('./pages/MovieDetails'));
const ForYou = lazy(() => import('./pages/ForYou'));
const Onboarding = lazy(() => import('./pages/Onboarding'));
const Collection = lazy(() => import('./pages/Collection'));
const Profile = lazy(() => import('./pages/Profile'));
const Lab = lazy(() => import('./pages/Lab'));
const Demo = lazy(() => import('./pages/Demo'));
class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() { return this.state.failed ? <div className="container page"><h1>Бірдеңе дұрыс болмады</h1><p>Бетті жаңартыңыз. Қате қайталанса, Backend қолжетімділігін тексеріңіз.</p><button className="button primary" onClick={() => window.location.reload()}>Бетті жаңарту</button></div> : this.props.children; }
}
export default function App() { const location = useLocation(); useEffect(() => { window.scrollTo({ top: 0, behavior: 'instant' }); const labels: Record<string, string> = { '/about': 'Жоба туралы', '/discover': 'Каталог', '/for-you': 'Сізге арналған', '/profile': 'Менің профилім', '/collection': 'Менің жинағым', '/lab': 'ML Lab', '/lab/demo': 'Профильдерді салыстыру', '/login': 'Кіру', '/register': 'Тіркелу', '/onboarding': 'Талғамды баптау' }; document.title = `${labels[location.pathname] ?? 'Келесі фильміңіз'} — CineMatch`; }, [location.pathname]); return <><Navbar /><main id="main" tabIndex={-1}><ErrorBoundary><Suspense fallback={<div className="container page"><Skeleton count={6} /></div>}><Routes><Route path="/" element={<Home />} /><Route path="/about" element={<About />} /><Route path="/discover" element={<Discover />} /><Route path="/movies/:id" element={<MovieDetails />} /><Route path="/login" element={<Auth key="login" />} /><Route path="/register" element={<Auth key="register" register />} /><Route path="/for-you" element={<Protected><ForYou /></Protected>} /><Route path="/onboarding" element={<Protected><Onboarding /></Protected>} /><Route path="/collection" element={<Protected><Collection /></Protected>} /><Route path="/profile" element={<Protected><Profile /></Protected>} /><Route path="/lab" element={<Lab />} /><Route path="/lab/demo" element={<Demo />} /><Route path="*" element={<div className="container page"><h1>Мұндай кадр жоқ</h1><p>Бет табылмады.</p><Link className="button primary" to="/">Басты бетке</Link></div>} /></Routes></Suspense></ErrorBoundary></main><footer className="footer container"><div className="brand">Cine<span>Match</span></div><p>Кино — жеке талғам. Таңдау — саналы.</p><div><Link to="/discover">Каталог</Link><Link to="/lab">ML Lab</Link><Link to="/about">Жоба туралы</Link></div><span className="small muted">Оқу жобасы · MovieLens тарихи деректері</span></footer></>; }
