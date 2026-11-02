import { prisma } from '../../../../lib_db';

export async function DELETE(_req: Request, { params }: { params: { id: string } }) {
  await prisma.project.delete({ where: { id: params.id } });
  return new Response(null, { status: 204 });
}
