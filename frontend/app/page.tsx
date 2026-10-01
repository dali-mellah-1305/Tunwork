import { RedirectIfAuthenticated } from "@/components/auth/RedirectIfAuthenticated";
import { Hero } from "@/components/home/Hero";
import { ProcessSection } from "@/components/home/ProcessSection";
import { FeaturesSection } from "@/components/home/FeaturesSection";
import { TestimonialsSection } from "@/components/home/TestimonialsSection";
import { PricingSection } from "@/components/home/PricingSection";

export default function HomePage() {
  return (
    <RedirectIfAuthenticated>
      <Hero />
      <ProcessSection />
      <FeaturesSection />
      <TestimonialsSection />
      <PricingSection />
    </RedirectIfAuthenticated>
  );
}
