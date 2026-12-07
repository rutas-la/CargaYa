-- ============================================================
-- CargaYa v2 · ELIMINAR USUARIOS desde la administración (por ejemplo, las cuentas de prueba)
-- Pegar UNA vez en Supabase → SQL Editor → Run. Se puede repetir sin problema.
-- ============================================================

-- Lista de cuentas para la administración: quién es, qué tiene y cuánto movimiento tiene.
create or replace function usuarios_lista() returns jsonb
language sql stable security definer set search_path = public, auth as $$
  select coalesce(jsonb_agg(x order by x->>'creado' desc), '[]'::jsonb) from (
    select jsonb_build_object(
      'uid', u.id,
      'tel', split_part(u.email, '@', 1),
      'nombre', coalesce(nullif(v.data->>'nombre', ''),
                         (select nullif(c.data->>'nombre', '') from compradores c where c.owner = u.id::text order by c.updated_at desc limit 1),
                         (select nullif(k.data->>'nombre', '') from carretilleros_movil m join carretilleros k on k.id = m.carr where m.uid = u.id limit 1),
                         nullif(u.raw_user_meta_data->>'nombre', ''), ''),
      'vendedor', v.id is not null,
      'placas', (select coalesce(jsonb_agg(c.id order by c.id), '[]'::jsonb) from compradores c where c.owner = u.id::text),
      'carretillero', exists (select 1 from carretilleros_movil m where m.uid = u.id),
      'admin', exists (select 1 from admins a where a.uid = u.id),
      'soy', u.id = auth.uid(),
      'creado', u.created_at,
      'ultimo', u.last_sign_in_at,
      'despachos', (select count(*) from despachos d
                     where d.vendedor = u.id::text
                        or d.placa in (select c.id from compradores c where c.owner = u.id::text)),
      'carrs', (select count(*) from carretilleros k where k.vendedor = u.id::text),
      'pagos', (select count(*) from pagos p where p.vendedor = u.id::text)
    ) x
    from auth.users u
    left join vendedores v on v.id = u.id::text
  ) s
  where es_admin() $$;

-- Elimina una cuenta y lo que es suyo. Con con_datos = true borra también sus despachos y pagos de mensualidad.
-- Devuelve lo que se borró, para que la pantalla de la administración lo quite al instante.
create or replace function eliminar_usuario(uid_borrar uuid, con_datos boolean default true) returns jsonb
language plpgsql security definer set search_path = public, auth as $$
declare
  tel text; nom text;
  placas text[]; carrs text[];
  desp text[] := '{}'; pag text[] := '{}';
  era_vendedor boolean;
begin
  if not es_admin() then raise exception 'Solo la administración'; end if;
  if uid_borrar = auth.uid() then return jsonb_build_object('error', 'No puedes eliminar tu propia cuenta.'); end if;
  if exists (select 1 from admins where uid = uid_borrar) then
    return jsonb_build_object('error', 'Es administrador: primero quítalo de la lista de Administradores.');
  end if;
  select split_part(email, '@', 1) into tel from auth.users where id = uid_borrar;
  if tel is null then return jsonb_build_object('error', 'Esa cuenta ya no existe.'); end if;

  select data->>'nombre', true into nom, era_vendedor from vendedores where id = uid_borrar::text;
  era_vendedor := coalesce(era_vendedor, false);
  if coalesce(nom, '') = '' then
    select data->>'nombre' into nom from compradores where owner = uid_borrar::text order by updated_at desc limit 1;
  end if;
  select coalesce(array_agg(id), '{}') into placas from compradores where owner = uid_borrar::text;
  select coalesce(array_agg(id), '{}') into carrs from carretilleros where vendedor = uid_borrar::text;

  if con_datos then
    with b as (delete from despachos where vendedor = uid_borrar::text or placa = any(placas) returning id)
      select coalesce(array_agg(id), '{}') into desp from b;
    with b as (delete from pagos where vendedor = uid_borrar::text returning id)
      select coalesce(array_agg(id), '{}') into pag from b;
  end if;

  delete from carretilleros where vendedor = uid_borrar::text;   -- y sus teléfonos y códigos de activación
  delete from compradores where owner = uid_borrar::text;
  delete from vendedores where id = uid_borrar::text;

  -- Las fotos que subió quedan, pero sin dueño (si no, Supabase podría negarse a borrar la cuenta)
  begin execute 'update storage.objects set owner = null where owner = $1' using uid_borrar; exception when others then null; end;
  begin execute 'update storage.objects set owner_id = null where owner_id = $1' using uid_borrar::text; exception when others then null; end;

  -- La cuenta: también se van su palabra secreta, sus avisos y su teléfono de carretillero
  delete from auth.users where id = uid_borrar;

  insert into actividad (m) values ('🗑 La administración eliminó la cuenta ' ||
    coalesce(nullif(nom, '') || ' · ', '') || 'teléfono ' || tel ||
    case when not con_datos then ''
         when cardinality(desp) = 1 then ' (1 despacho borrado)'
         else ' (' || cardinality(desp) || ' despachos borrados)' end);

  return jsonb_build_object('ok', true, 'vendedor', case when era_vendedor then uid_borrar::text end,
    'placas', to_jsonb(placas), 'carrs', to_jsonb(carrs), 'despachos', to_jsonb(desp), 'pagos', to_jsonb(pag));
end $$;

revoke all on function usuarios_lista() from anon, public;
revoke all on function eliminar_usuario(uuid, boolean) from anon, public;
grant execute on function usuarios_lista() to authenticated;
grant execute on function eliminar_usuario(uuid, boolean) to authenticated;

notify pgrst, 'reload schema';
