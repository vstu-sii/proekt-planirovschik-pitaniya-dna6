export type DisplayMeal = {
  name: string
  meal_type: string
  ingredients: { name: string; amount_g: number }[]
}

const genericNames = new Set([
  'завтрак',
  'обед',
  'ужин',
  'перекус',
  'breakfast',
  'lunch',
  'dinner',
  'snack',
])

export function mealTitle(meal: DisplayMeal): string {
  const name = meal.name.trim()
  if (name && !genericNames.has(name.toLocaleLowerCase('ru'))) return name
  const products = meal.ingredients
    .map((item) => item.name.trim())
    .filter(Boolean)
  return products.length
    ? `Блюдо: ${products.join(', ')}`
    : 'Блюдо без названия'
}

export function ingredientLabel(
  ingredient: DisplayMeal['ingredients'][number],
): string {
  return `${ingredient.name} — ${Math.round(ingredient.amount_g)} г`
}
