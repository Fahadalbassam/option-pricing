import { PricingWorkbench } from "@/components/pricing-workbench";

export default function Home() {
  return (
    <main className="page-shell">
      <section className="hero-panel">
        <p className="hero-kicker">Computational Finance Project</p>
        <h1>European Call Option Pricing</h1>
        <p className="hero-copy">
          Compare the analytical Black-Scholes formula with Monte Carlo simulation for a European
          call option. Enter the inputs, run one method or both, and see the prices, runtimes and
          the difference between them.
        </p>
        <div className="hero-meta">
          <span>Black-Scholes formula</span>
          <span>Monte Carlo simulation</span>
          <span>Side-by-side comparison</span>
        </div>
      </section>

      <PricingWorkbench />
    </main>
  );
}
