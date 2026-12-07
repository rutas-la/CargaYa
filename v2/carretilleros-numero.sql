-- ============================================================
-- CargaYa v2 · NÚMERO ÚNICO DE CARRETILLERO EN TODO EL MERCADO
-- Antes cada vendedor numeraba los suyos desde #01, así que había varios #01.
-- Desde ahora el número es único en todo el mercado (#001, #002, …) y nunca se repite.
-- Pegar UNA vez en Supabase → SQL Editor → Run. Se puede repetir sin problema.
-- ============================================================

-- 1) La primera vez: renumerar a todos por orden de alta y crear el contador
do $$
declare r record; n int := 0;
begin
  if not exists (select 1 from pg_class where relkind = 'S' and relname = 'carretillero_num_seq') then
    for r in select id from carretilleros order by coalesce((data->>'creado')::numeric, 0), id loop
      n := n + 1;
      update carretilleros set data = jsonb_set(data, '{num}', to_jsonb(lpad(n::text, 3, '0'))) where id = r.id;
      insert into actividad (m) select '🔢 El carretillero ' || coalesce(nullif(data->>'nombre', '') || ' ', '') ||
        'ahora es el #' || lpad(n::text, 3, '0') from carretilleros where id = r.id;
    end loop;
    create sequence carretillero_num_seq;
    if n > 0 then perform setval('carretillero_num_seq', n); end if;
  end if;
end $$;

-- 2) Ningún número se repite
create unique index if not exists carretilleros_num_unico on carretilleros ((data->>'num'));

-- 3) El número lo pone la base: al crear, si falta o ya existe, toma el siguiente; después no cambia nunca
create or replace function carr_num() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if tg_op = 'UPDATE' then
    if old.data ? 'num' then new.data := jsonb_set(new.data, '{num}', old.data->'num'); end if;
  elsif coalesce(new.data->>'num', '') = ''
     or exists (select 1 from carretilleros where data->>'num' = new.data->>'num' and id <> new.id) then
    new.data := jsonb_set(new.data, '{num}', to_jsonb(lpad(nextval('carretillero_num_seq')::text, 3, '0')));
  end if;
  return new;
end $$;
drop trigger if exists carr_num on carretilleros;
create trigger carr_num before insert or update on carretilleros for each row execute function carr_num();

-- 4) La app pide el número antes de crear el carretillero, para mostrarlo al instante
create or replace function nuevo_num_carretillero() returns text
language plpgsql security definer set search_path = public as $$
begin
  if not (es_vendedor() or es_admin()) then raise exception 'Solo vendedores o administración'; end if;
  return lpad(nextval('carretillero_num_seq')::text, 3, '0');
end $$;
revoke all on function nuevo_num_carretillero() from anon, public;
grant execute on function nuevo_num_carretillero() to authenticated;

notify pgrst, 'reload schema';
