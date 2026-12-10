import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Eye, EyeOff, Film } from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../lib/auth';

export default function Auth({ register = false }: { register?: boolean }) {
  const { user, login } = useAuth(); const navigate = useNavigate(); const location = useLocation();
  const [signedInOnArrival] = useState(!!user);
  const [show, setShow] = useState(false); const [busy, setBusy] = useState(false); const [error, setError] = useState('');
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); const data = new FormData(e.currentTarget); const username = String(data.get('username')).trim(); const password = String(data.get('password'));
    setBusy(true); setError('');
    try { if (register) await api.register({ username, email: String(data.get('email')).trim(), password }); await login(username, password); const state = location.state as { from?: string } | null; navigate(register ? '/onboarding' : state?.from?.startsWith('/') && !state.from.startsWith('//') ? state.from : '/for-you', { replace: true }); }
    catch (err) { setError(err instanceof Error ? err.message : 'Кіру мүмкін болмады'); } finally { setBusy(false); }
  }
  if (signedInOnArrival) return <Navigate to="/for-you" replace />;
  return <div className="auth-layout container"><div className="auth-editorial"><span className="eyebrow">КИНОҒА ЖЕКЕ КӨЗҚАРАС</span><h1>Жақсы кино —<br /><em>сіздің талғамыңыз.</em></h1><p>Ұнағанын сақтаңыз, хикаяларды бағалаңыз және өзіңізге сай фильмдерді ашыңыз.</p><div className="auth-frame" aria-hidden="true"><Film size={80} strokeWidth={.5} /><span>CINEMATCH<br />ЖЕКЕ КИНО КЛУБЫ</span></div></div><section className="auth-panel"><span className="eyebrow">CINEMATCH АККАУНТЫ</span><h2>{register ? 'Кино әлеміндегі орныңыз' : 'Қайта қош келдіңіз'}</h2><p className="muted">{register ? 'Аккаунт ашып, кино талғамыңызды қалыптастырыңыз.' : 'Фильмдеріңіз сізді күтіп тұр.'}</p><form onSubmit={e => void submit(e)}><label>{register ? 'Пайдаланушы аты' : 'Пайдаланушы аты немесе пошта'}<input name="username" autoComplete="username" required minLength={3} maxLength={register ? 40 : 254} pattern={register ? '[a-zA-Z0-9_]+' : undefined} placeholder={register ? 'Латын әріптері, сандар, _' : 'Логиніңіз'} /></label>{register && <label>Электрондық пошта<input type="email" name="email" autoComplete="email" required maxLength={254} placeholder="you@example.com" /></label>}<label>Құпиясөз<div className="password-field"><input type={show ? 'text' : 'password'} name="password" autoComplete={register ? 'new-password' : 'current-password'} required minLength={register ? 10 : 1} maxLength={128} placeholder={register ? 'Кемінде 10 таңба' : 'Құпиясөзіңіз'} /><button type="button" className="icon-button" aria-label={show ? 'Құпиясөзді жасыру' : 'Құпиясөзді көрсету'} onClick={() => setShow(!show)}>{show ? <EyeOff size={18} /> : <Eye size={18} />}</button></div></label>{error && <p className="form-error" role="alert">{error}</p>}<button className="button primary full" disabled={busy}>{busy ? 'Күте тұрыңыз…' : register ? 'Аккаунт ашу' : 'Кіру'}</button></form><p className="auth-switch">{register ? 'Аккаунтыңыз бар ма?' : 'Әлі аккаунтыңыз жоқ па?'} <Link to={register ? '/login' : '/register'}>{register ? 'Кіру' : 'Тіркелу'}</Link></p><p className="muted small">Сессия тек осы қойындының жадында сақталады. Бетті жаңартқаннан кейін қайта кіру қажет.</p></section></div>;
}
