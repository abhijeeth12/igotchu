import { prisma } from '../lib_db';
export default async function Page() {
  const res = await fetch(process.env.STATS_URL!);
  return <h1>Projects</h1>;
}
