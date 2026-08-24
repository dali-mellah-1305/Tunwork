import { Container } from "@/components/layout/Container";
import styles from "./TestimonialsSection.module.css";

const TESTIMONIALS = [
  {
    quote: "En dix minutes j'avais un CV bien mieux structuré que celui sur lequel je bloquais depuis des semaines.",
    name: "Sarah L.",
    role: "Chef de projet digital",
    initials: "SL",
  },
  {
    quote: "Le score ATS m'a permis de comprendre pourquoi mes candidatures n'aboutissaient pas.",
    name: "Mehdi K.",
    role: "Ingénieur logiciel",
    initials: "MK",
  },
  {
    quote: "L'adaptation multilingue m'a fait gagner un temps précieux pour mes candidatures à l'international.",
    name: "Anaïs D.",
    role: "Consultante RH",
    initials: "AD",
  },
];

export function TestimonialsSection() {
  return (
    <section className={styles.section} id="temoignages">
      <Container>
        <div className={styles.heading}>
          <span className={styles.eyebrow}>Ils utilisent TunWork</span>
          <h2 className={styles.title}>Des candidats qui décrochent plus d&apos;entretiens</h2>
          <p className={styles.subtitle}>Rejoignez les personnes qui ont déjà transformé leur candidature.</p>
        </div>

        <div className={styles.grid}>
          {TESTIMONIALS.map((testimonial) => (
            <div className={styles.card} key={testimonial.name}>
              <p className={styles.quote}>&laquo; {testimonial.quote} &raquo;</p>
              <div className={styles.person}>
                <span className={styles.avatar} aria-hidden="true">
                  {testimonial.initials}
                </span>
                <div>
                  <div className={styles.name}>{testimonial.name}</div>
                  <div className={styles.role}>{testimonial.role}</div>
                </div>
              </div>
            </div>
          ))}
        </div>
      </Container>
    </section>
  );
}
