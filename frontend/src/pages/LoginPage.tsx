import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Sparkles,
  Bot,
  BarChart3,
  ShieldCheck,
  Eye,
  EyeOff,
  ArrowRight,
  Building2,
  Loader2,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export function LoginPage() {
  const { login, register } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [showPw, setShowPw] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  // Login fields
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');

  // Register business account fields
  const [fullName, setFullName] = useState('');
  const [companyName, setCompanyName] = useState('');
  const [industry, setIndustry] = useState('SaaS & Technology');
  const [jobTitle, setJobTitle] = useState('Marketing Director');
  const [loadDemoData, setLoadDemoData] = useState(true);
  const [demoModeEnabled, setDemoModeEnabled] = useState(true);

  useEffect(() => {
    fetch('/api/auth/config')
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d && typeof d.demo_mode === 'boolean') {
          setDemoModeEnabled(d.demo_mode);
          if (!d.demo_mode) setLoadDemoData(false);
        }
      })
      .catch(() => {});
  }, []);

  const fillDemo = () => {
    setMode('login');
    setEmail('demo@marketmind.ai');
    setPassword('MarketMind2026!');
    setError('');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      if (mode === 'login') {
        await login(email.trim(), password);
        showToast('Welcome back to MARKETMIND AI', 'success');
      } else {
        if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
          setError('Password must be at least 8 characters and include a letter and a number.');
          setSubmitting(false);
          return;
        }
        await register({
          full_name: fullName.trim(),
          email: email.trim(),
          password,
          company_name: companyName.trim(),
          industry,
          job_title: jobTitle.trim(),
          load_demo_data: loadDemoData,
        });
        showToast(`Business workspace created for ${companyName.trim()}`, 'success');
      }
      navigate('/');
    } catch (err: any) {
      setError(err.message || 'Authentication failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#0b111c] text-[#f8fafc] flex">
      {/* Left Brand Showcase */}
      <div className="hidden lg:flex lg:w-[52%] relative overflow-hidden bg-[#101827] border-r border-[#1f2b3e] p-12 flex-col justify-between">
        <div
          className="absolute inset-0 pointer-events-none opacity-40"
          style={{
            backgroundImage:
              'radial-gradient(circle at 20% 20%, rgba(20,217,197,0.18), transparent 42%), radial-gradient(circle at 80% 75%, rgba(139,92,246,0.16), transparent 40%)',
          }}
        />
        <div className="relative z-10 flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#14d9c5]/15 border border-[#14d9c5]/40 flex items-center justify-center text-[#14d9c5]">
            <Sparkles className="w-5 h-5" />
          </div>
          <div>
            <div className="text-lg font-bold tracking-tight">MARKETMIND AI</div>
            <div className="text-xs text-[#14d9c5]">Autonomous Marketing Intelligence</div>
          </div>
        </div>

        <div className="relative z-10 max-w-lg space-y-6">
          <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-[11px] font-medium bg-[#14d9c5]/10 text-[#14d9c5] border border-[#14d9c5]/25">
            Commercial Business Workspace
          </span>
          <h1 className="text-4xl font-bold leading-tight tracking-tight">
            Plan, create, analyze, and optimize every campaign from one AI command center.
          </h1>
          <p className="text-sm text-slate-400 leading-relaxed">
            Built for modern marketing teams. Coordinate 8 specialized AI agents, manage multi-channel campaigns, calculate true ROAS/ROI, and approve optimizations with full human oversight.
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2">
            {[
              { icon: Bot, title: '8 AI Agents', desc: 'Coordinated research to optimization' },
              { icon: BarChart3, title: 'Real KPI Math', desc: 'CTR, CPC, CPA, ROAS & ROI' },
              { icon: ShieldCheck, title: 'Human-in-Loop', desc: 'Zero unapproved ad spend changes' },
            ].map(({ icon: Icon, title, desc }) => (
              <div key={title} className="rounded-xl border border-slate-800 bg-[#0b111c]/60 p-3.5">
                <Icon className="w-4 h-4 text-[#14d9c5] mb-2" />
                <div className="text-xs font-semibold text-white">{title}</div>
                <div className="text-[11px] text-slate-400 mt-0.5">{desc}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="relative z-10 flex items-center justify-between text-[11px] text-slate-500">
          <span>Standalone intelligence platform • No external ad accounts required</span>
          <span>v1.0.0</span>
        </div>
      </div>

      {/* Right Auth Form */}
      <div className="flex-1 flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md space-y-6">
          <div className="lg:hidden flex items-center gap-2.5 justify-center">
            <div className="w-9 h-9 rounded-xl bg-[#14d9c5]/15 border border-[#14d9c5]/40 flex items-center justify-center text-[#14d9c5]">
              <Sparkles className="w-4 h-4" />
            </div>
            <div>
              <div className="text-base font-bold">MARKETMIND AI</div>
              <div className="text-[10px] text-[#14d9c5]">Autonomous Marketing Intelligence</div>
            </div>
          </div>

          <div className="mm-card bg-[#101827] border-[#243247] p-7 shadow-2xl space-y-5">
            <div>
              <h2 className="text-xl font-bold text-white">
                {mode === 'login' ? 'Sign in to Business Account' : 'Create Business Account'}
              </h2>
              <p className="text-xs text-slate-400 mt-1">
                {mode === 'login'
                  ? 'Access your marketing workspace, campaigns, and AI agents.'
                  : 'Launch a dedicated workspace for your brand and team.'}
              </p>
            </div>

            {/* Mode Switcher */}
            <div className="grid grid-cols-2 p-1 rounded-xl bg-[#0b111c] border border-slate-800">
              <button
                type="button"
                onClick={() => {
                  setMode('login');
                  setError('');
                }}
                className={`py-2 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                  mode === 'login' ? 'bg-[#14d9c5] text-[#0b111c]' : 'text-slate-400 hover:text-white'
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode('register');
                  setError('');
                }}
                className={`py-2 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                  mode === 'register' ? 'bg-[#14d9c5] text-[#0b111c]' : 'text-slate-400 hover:text-white'
                }`}
              >
                Create Business Account
              </button>
            </div>

            {error && (
              <div className="px-3.5 py-2.5 rounded-lg text-xs bg-rose-500/10 border border-rose-500/30 text-rose-300">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-3.5">
              {mode === 'register' && (
                <>
                  <div>
                    <label className="mm-label text-slate-300">Full Name</label>
                    <input
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="Jordan Patel"
                      className="mm-input bg-[#0b111c] border-slate-700 text-white"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="mm-label text-slate-300">Business / Company</label>
                      <input
                        required
                        value={companyName}
                        onChange={(e) => setCompanyName(e.target.value)}
                        placeholder="Acme Digital"
                        className="mm-input bg-[#0b111c] border-slate-700 text-white"
                      />
                    </div>
                    <div>
                      <label className="mm-label text-slate-300">Industry</label>
                      <select
                        value={industry}
                        onChange={(e) => setIndustry(e.target.value)}
                        className="mm-input bg-[#0b111c] border-slate-700 text-white"
                      >
                        <option>SaaS & Technology</option>
                        <option>E-Commerce & DTC</option>
                        <option>Healthcare & Wellness</option>
                        <option>FinTech & Banking</option>
                        <option>Education & EdTech</option>
                        <option>Real Estate</option>
                        <option>Agency & Consulting</option>
                      </select>
                    </div>
                  </div>
                  <div>
                    <label className="mm-label text-slate-300">Job Title</label>
                    <input
                      value={jobTitle}
                      onChange={(e) => setJobTitle(e.target.value)}
                      placeholder="Marketing Director"
                      className="mm-input bg-[#0b111c] border-slate-700 text-white"
                    />
                  </div>
                </>
              )}

              <div>
                <label className="mm-label text-slate-300">Business Email</label>
                <input
                  required
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@company.com"
                  className="mm-input bg-[#0b111c] border-slate-700 text-white"
                />
              </div>

              <div>
                <label className="mm-label text-slate-300">Password</label>
                <div className="relative">
                  <input
                    required
                    type={showPw ? 'text' : 'password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={mode === 'login' ? 'Enter password' : 'Min 8 chars (letter + number)'}
                    className="mm-input bg-[#0b111c] border-slate-700 text-white pr-10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPw((v) => !v)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white cursor-pointer"
                  >
                    {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              {mode === 'register' && demoModeEnabled && (
                <label className="flex items-start gap-2.5 text-[11px] text-slate-300 pt-1 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={loadDemoData}
                    onChange={(e) => setLoadDemoData(e.target.checked)}
                    className="mt-0.5 accent-[#14d9c5]"
                  />
                  <span>Load clearly labeled simulated demo data into my new workspace (can be cleared anytime in Settings).</span>
                </label>
              )}

              <button
                type="submit"
                disabled={submitting}
                className="w-full py-2.5 rounded-xl bg-[#14d9c5] hover:bg-[#11c4b2] text-[#0b111c] text-sm font-semibold flex items-center justify-center gap-2 transition-colors disabled:opacity-50 cursor-pointer mt-2"
              >
                {submitting ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <>
                    <span>{mode === 'login' ? 'Sign In to Workspace' : 'Launch Business Workspace'}</span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </form>

            {/* Demo Account Helper */}
            {demoModeEnabled && (
              <div className="pt-4 border-t border-slate-800">
                <div className="flex items-center justify-between gap-2 rounded-xl bg-[#0b111c] border border-slate-800 p-3">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <Building2 className="w-4 h-4 text-[#8b5cf6] shrink-0" />
                    <div className="truncate">
                      <div className="text-[11px] font-semibold text-white">Preloaded Business Demo Account</div>
                      <div className="text-[10px] text-slate-400 truncate">demo@marketmind.ai / MarketMind2026!</div>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={fillDemo}
                    className="px-2.5 py-1.5 rounded-lg text-[11px] font-semibold bg-[#8b5cf6]/20 text-[#c4b5fd] border border-[#8b5cf6]/35 hover:bg-[#8b5cf6]/35 cursor-pointer shrink-0"
                  >
                    Use Demo
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
