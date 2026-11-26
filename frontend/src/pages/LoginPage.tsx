import { BrandMark } from '@/components/brand/BrandMark';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { LoginForm } from '@/features/auth/LoginForm';

export function LoginPage() {
  return (
    <main className="grid min-h-screen lg:grid-cols-[minmax(0,1fr)_minmax(420px,520px)]">
      <section className="relative hidden flex-col justify-between overflow-hidden border-r border-ink-700/60 p-12 lg:flex">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_20%_15%,rgba(56,189,248,0.16),transparent_36%)]" />
        <div className="relative flex items-center gap-4">
          <span className="text-accent-400">
            <BrandMark className="h-12 w-12" />
          </span>
          <div>
            <p className="text-xl font-bold tracking-[0.2em] text-slate-100">KERBSENTRA</p>
            <p className="text-sm text-slate-400">Detect. Correlate. Investigate. Respond.</p>
          </div>
        </div>
        <div className="relative max-w-xl space-y-5">
          <h1 className="text-4xl font-semibold leading-tight tracking-tight text-slate-100">
            Identity threat intelligence for the security operations lab.
          </h1>
          <p className="text-base leading-relaxed text-slate-400">
            Investigate from stored evidence, follow identity relationships, and keep every
            conclusion traceable to its source.
          </p>
        </div>
        <p className="relative text-xs text-slate-500">
          Security operations console. Access is governed by the KERBSENTRA API and operator
          permissions.
        </p>
      </section>

      <section className="flex items-center justify-center p-6 sm:p-10">
        <Card className="w-full max-w-md">
          <CardHeader className="gap-2 pb-4">
            <div className="mb-2 text-accent-400 lg:hidden">
              <BrandMark className="h-10 w-10" />
            </div>
            <CardTitle className="text-xl">Operator sign in</CardTitle>
            <CardDescription>
              Use an operator account created by the bootstrap or administration API.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <LoginForm />
          </CardContent>
        </Card>
      </section>
    </main>
  );
}
