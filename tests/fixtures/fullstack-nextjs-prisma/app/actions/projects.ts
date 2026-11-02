'use server';
import { prisma } from '../../lib_db';

export async function renameProject(id: string, title: string) {
  await prisma.project.update({ where: { id }, data: { name: title } });
}
