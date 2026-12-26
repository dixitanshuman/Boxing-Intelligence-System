import { TOPICS, type Topic } from "@/lib/topics";

/** The (i) button beside a chart or number. A plain link, so the browser marks the section it lands on. */
export const Info = ({ topic }: { topic: Topic }) =>
  <a className="info" href={`/data#${topic}`} aria-label={`How this works: ${TOPICS[topic]}`} title={`How this works: ${TOPICS[topic]}`}><span aria-hidden>i</span></a>;
