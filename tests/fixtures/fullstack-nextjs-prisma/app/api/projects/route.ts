import { getServerSession } from 'next-auth';
import { prisma } from '../../../lib_db';

export async function GET() {
  const session = await getServerSession();
  if (!session) return new Response('unauthorized', { status: 401 });
  const projects = await prisma.project.findMany({ where: { ownerId: session.user.id } });
  return Response.json(projects);
}
