import { StatusBar } from 'expo-status-bar'
import { useCallback, useEffect, useState } from 'react'
import {
  ActivityIndicator,
  Pressable,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native'

import {
  messageFromPlanException,
  planFailureFromResponse,
  PlanRequestError,
} from './planErrors'
import { ingredientLabel, mealTitle } from './mealPresentation'

type Screen =
  'auth' | 'profile' | 'pantry' | 'loading' | 'plan' | 'shopping' | 'error'
type NavigationScreen = 'profile' | 'pantry' | 'plan'
type Goal = 'снижение веса' | 'поддержание веса' | 'набор веса'
type AuthSession = { access_token: string; email: string }

type ApiMeal = {
  name: string
  meal_type: string
  ingredients: { name: string; amount_g: number }[]
  cook_time_min: number
}

type PlanResponse = {
  request_id: string
  days: { day: number; meals: ApiMeal[] }[]
  shopping_list: { name: string; amount_g: number; estimated_cost: number }[]
  totals: {
    cost: number
    currency: string
    calories: number
    protein_g: number
    fat_g: number
    carbs_g: number
    target_calories_per_day: number
  }
  validation: {
    schema_valid: boolean
    constraints_valid: boolean
    retry_count: number
  }
}

const screens: NavigationScreen[] = ['profile', 'pantry', 'plan']
const apiUrl = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000'
const extraExclusions = ['арахис', 'сельдерей', 'рыба', 'соя', 'кунжут']

function initialScreen(): Screen {
  if (typeof window === 'undefined') return 'auth'
  const requested = new URLSearchParams(window.location.search).get('screen')
  if (screens.includes(requested as NavigationScreen))
    return requested as NavigationScreen
  return readSession() ? 'profile' : 'auth'
}

function readSession(): AuthSession | null {
  if (typeof window === 'undefined') return null
  try {
    const raw = window.localStorage.getItem('meal-planner-session')
    if (!raw) return null
    const parsed: unknown = JSON.parse(raw)
    if (
      parsed &&
      typeof parsed === 'object' &&
      'access_token' in parsed &&
      'email' in parsed &&
      typeof parsed.access_token === 'string' &&
      typeof parsed.email === 'string'
    )
      return parsed as AuthSession
  } catch {
    // A corrupted browser entry is treated as a signed-out session.
  }
  return null
}

function AuthScreen({
  onSubmit,
  onGuest,
  error,
  busy,
}: {
  onSubmit: (
    mode: 'login' | 'register',
    email: string,
    password: string,
  ) => void
  onGuest: () => void
  error: string
  busy: boolean
}) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  return (
    <ScrollView contentContainerStyle={styles.content}>
      <Header
        step="Личный кабинет"
        title={mode === 'login' ? 'Войти в аккаунт' : 'Создать аккаунт'}
        subtitle="Ваши планы будут доступны после повторного входа."
      />
      <View style={styles.card}>
        <Text style={styles.label}>Email</Text>
        <TextInput
          value={email}
          onChangeText={setEmail}
          autoCapitalize="none"
          keyboardType="email-address"
          autoComplete="email"
          style={styles.input}
        />
        <Text style={styles.label}>Пароль (не менее 12 символов)</Text>
        <TextInput
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
          style={styles.input}
        />
        {error ? <Text style={styles.validationError}>{error}</Text> : null}
        {busy ? (
          <ActivityIndicator color={colors.green} />
        ) : (
          <PrimaryButton
            title={mode === 'login' ? 'Войти' : 'Зарегистрироваться'}
            onPress={() => onSubmit(mode, email, password)}
          />
        )}
      </View>
      <PrimaryButton
        title={mode === 'login' ? 'Создать аккаунт' : 'Уже есть аккаунт? Войти'}
        onPress={() => setMode(mode === 'login' ? 'register' : 'login')}
      />
      <PrimaryButton title="Продолжить с тестовым ключом" onPress={onGuest} />
    </ScrollView>
  )
}

function Header({
  step,
  title,
  subtitle,
}: {
  step: string
  title: string
  subtitle: string
}) {
  return (
    <View style={styles.header}>
      <Text style={styles.brand}>ЕДА · ПРОСТО</Text>
      <Text style={styles.step}>{step}</Text>
      <Text style={styles.title}>{title}</Text>
      <Text style={styles.subtitle}>{subtitle}</Text>
    </View>
  )
}

function Field({
  label,
  value,
  suffix,
  onChangeText,
}: {
  label: string
  value: string
  suffix?: string
  onChangeText: (value: string) => void
}) {
  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      <View style={styles.inputRow}>
        <TextInput
          keyboardType="numeric"
          onChangeText={onChangeText}
          style={styles.input}
          value={value}
        />
        {suffix && <Text style={styles.suffix}>{suffix}</Text>}
      </View>
    </View>
  )
}

function Chip({
  children,
  active = false,
  onPress,
}: {
  children: string
  active?: boolean
  onPress: () => void
}) {
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      style={[styles.chip, active && styles.chipActive]}
    >
      <Text style={[styles.chipText, active && styles.chipTextActive]}>
        {children}
      </Text>
    </Pressable>
  )
}

function PrimaryButton({
  title,
  onPress,
}: {
  title: string
  onPress: () => void
}) {
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      style={styles.button}
    >
      <Text style={styles.buttonText}>{title}</Text>
    </Pressable>
  )
}

function ProfileScreen({
  height,
  weight,
  budget,
  goal,
  maxCookTime,
  days,
  apiKey,
  accountEmail,
  error,
  setHeight,
  setWeight,
  setBudget,
  setGoal,
  setMaxCookTime,
  setDays,
  setApiKey,
  openRecent,
  next,
}: {
  height: string
  weight: string
  budget: string
  goal: Goal
  maxCookTime: number
  days: number
  apiKey: string
  accountEmail: string | null
  error: string
  setHeight: (value: string) => void
  setWeight: (value: string) => void
  setBudget: (value: string) => void
  setGoal: (value: Goal) => void
  setMaxCookTime: (value: number) => void
  setDays: (value: number) => void
  setApiKey: (value: string) => void
  openRecent: () => void
  next: () => void
}) {
  return (
    <ScrollView contentContainerStyle={styles.content}>
      <Header
        step="Шаг 1 из 2"
        title="Настроим рацион под вас"
        subtitle="Данные нужны, чтобы рассчитать бюджет и ориентиры КБЖУ."
      />
      <View style={styles.card}>
        <Text style={styles.sectionTitle}>Основные параметры</Text>
        {accountEmail ? (
          <Text style={styles.noticeText}>Аккаунт: {accountEmail}</Text>
        ) : (
          <>
            <Text style={styles.label}>Тестовый ключ доступа</Text>
            <TextInput
              value={apiKey}
              onChangeText={setApiKey}
              secureTextEntry
              autoCapitalize="none"
              placeholder="Выдаётся командой проекта"
              style={styles.input}
            />
          </>
        )}
        <View style={styles.columns}>
          <Field
            label="Рост"
            value={height}
            suffix="см"
            onChangeText={setHeight}
          />
          <Field
            label="Вес"
            value={weight}
            suffix="кг"
            onChangeText={setWeight}
          />
        </View>
        <Field
          label="Бюджет на выбранный период"
          value={budget}
          suffix="₽"
          onChangeText={setBudget}
        />
        <Text style={styles.label}>Цель</Text>
        <View style={styles.chips}>
          <Chip
            active={goal === 'снижение веса'}
            onPress={() => setGoal('снижение веса')}
          >
            Снизить вес
          </Chip>
          <Chip
            active={goal === 'поддержание веса'}
            onPress={() => setGoal('поддержание веса')}
          >
            Поддерживать
          </Chip>
          <Chip
            active={goal === 'набор веса'}
            onPress={() => setGoal('набор веса')}
          >
            Набрать вес
          </Chip>
        </View>
        <Text style={styles.label}>На сколько дней</Text>
        <View style={styles.chips}>
          {[1, 3, 7].map((count) => (
            <Chip
              key={count}
              active={days === count}
              onPress={() => setDays(count)}
            >
              {count === 1 ? '1 день' : count === 3 ? '3 дня' : '7 дней'}
            </Chip>
          ))}
        </View>
        <Text style={styles.label}>Сколько готовить одно блюдо</Text>
        <View style={styles.chips}>
          <Chip active={maxCookTime === 15} onPress={() => setMaxCookTime(15)}>
            до 15 мин
          </Chip>
          <Chip active={maxCookTime === 30} onPress={() => setMaxCookTime(30)}>
            до 30 мин
          </Chip>
          <Chip
            active={maxCookTime === 240}
            onPress={() => setMaxCookTime(240)}
          >
            не важно
          </Chip>
        </View>
        {error ? <Text style={styles.validationError}>{error}</Text> : null}
      </View>
      <PrimaryButton title="Продолжить" onPress={next} />
      {accountEmail ? (
        <PrimaryButton title="Открыть последний план" onPress={openRecent} />
      ) : null}
      <Text style={styles.privacy}>Для быстрой проверки выберите 1 день.</Text>
    </ScrollView>
  )
}

function PantryScreen({
  products,
  catalogLoading,
  catalogError,
  formError,
  reloadCatalog,
  pantry,
  preferred,
  excluded,
  togglePantry,
  setPantryAmount,
  togglePreferred,
  toggleExcluded,
  next,
}: {
  products: string[]
  catalogLoading: boolean
  catalogError: string
  formError: string
  reloadCatalog: () => void
  pantry: Record<string, string>
  preferred: string[]
  excluded: string[]
  togglePantry: (name: string) => void
  setPantryAmount: (name: string, value: string) => void
  togglePreferred: (name: string) => void
  toggleExcluded: (name: string) => void
  next: () => void
}) {
  const exclusions = [...new Set([...extraExclusions, ...products])]
  return (
    <ScrollView contentContainerStyle={styles.content}>
      <Header
        step="Шаг 2 из 2"
        title="Выберите продукты"
        subtitle="Отметьте запасы дома, пожелания для меню и продукты, которые нельзя использовать."
      />
      <View style={styles.card}>
        <Text style={styles.sectionTitle}>Продукты дома</Text>
        {catalogLoading && <ActivityIndicator color={colors.green} />}
        {catalogError ? (
          <View>
            <Text style={styles.validationError}>{catalogError}</Text>
            <PrimaryButton title="Повторить загрузку" onPress={reloadCatalog} />
          </View>
        ) : null}
        {products.map((name) => {
          const selected = pantry[name] !== undefined
          return (
            <View key={name}>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={`${selected ? 'Убрать' : 'Добавить'} ${name} из запасов`}
                onPress={() => togglePantry(name)}
                style={styles.productRow}
              >
                <View style={styles.productIcon}>
                  <Text>{selected ? '✓' : '＋'}</Text>
                </View>
                <View style={styles.productText}>
                  <Text style={styles.productName}>{name}</Text>
                  <Text style={styles.productAmount}>
                    {selected ? 'В запасах' : 'Нажмите, чтобы добавить'}
                  </Text>
                </View>
                <Text style={styles.remove}>{selected ? '×' : ''}</Text>
              </Pressable>
              {selected && (
                <View style={styles.amountRow}>
                  <Text style={styles.label}>Количество, г</Text>
                  <TextInput
                    accessibilityLabel={`Количество ${name} в граммах`}
                    keyboardType="numeric"
                    onChangeText={(value) => setPantryAmount(name, value)}
                    style={styles.amountInput}
                    value={pantry[name]}
                  />
                </View>
              )}
            </View>
          )
        })}
      </View>
      <View style={styles.notice}>
        <Text style={styles.noticeTitle}>Хочу видеть в меню</Text>
        <Text style={styles.noticeText}>
          Пожелания передаются модели. План может не включить их, если мешают
          ограничения или бюджет.
        </Text>
        <View style={[styles.chips, styles.restrictionChips]}>
          {products.map((name) => (
            <Chip
              key={name}
              active={preferred.includes(name)}
              onPress={() => togglePreferred(name)}
            >
              {name}
            </Chip>
          ))}
        </View>
      </View>
      <View style={styles.notice}>
        <Text style={styles.noticeTitle}>Аллергии и исключения</Text>
        <Text style={styles.noticeText}>
          Запрещённые продукты сервер проверит перед сохранением плана.
        </Text>
        <View style={[styles.chips, styles.restrictionChips]}>
          {exclusions.map((name) => (
            <Chip
              key={name}
              active={excluded.includes(name)}
              onPress={() => toggleExcluded(name)}
            >
              {`Исключить: ${name}`}
            </Chip>
          ))}
        </View>
      </View>
      {formError ? (
        <Text style={styles.validationError}>{formError}</Text>
      ) : null}
      <PrimaryButton title="Составить план" onPress={next} />
      <Text style={styles.privacy}>
        Обычно генерация занимает меньше минуты
      </Text>
    </ScrollView>
  )
}

function PlanScreen({
  plan,
  budget,
  preferred,
  onOpenShopping,
}: {
  plan: PlanResponse
  budget: number
  preferred: string[]
  onOpenShopping: () => void
}) {
  const mealTypes: Record<string, string> = {
    breakfast: 'Завтрак',
    lunch: 'Обед',
    dinner: 'Ужин',
    snack: 'Перекус',
  }
  return (
    <ScrollView contentContainerStyle={styles.content}>
      <Header
        step="План готов"
        title="Ваш план питания"
        subtitle={`Рацион на ${plan.days.length} дн. с учётом бюджета и запасов.`}
      />
      <View style={styles.summary}>
        <View>
          <Text style={styles.summaryValue}>
            {Math.round(plan.totals.target_calories_per_day)}
          </Text>
          <Text style={styles.summaryLabel}>цель ккал/день</Text>
        </View>
        <View>
          <Text style={styles.summaryValue}>
            {Math.round(plan.totals.protein_g / Math.max(1, plan.days.length))}{' '}
            г
          </Text>
          <Text style={styles.summaryLabel}>белок</Text>
        </View>
        <View>
          <Text style={styles.summaryValue}>
            {Math.round(plan.totals.cost)} ₽
          </Text>
          <Text style={styles.summaryLabel}>стоимость</Text>
        </View>
      </View>
      {plan.days.map((day) => (
        <View key={day.day}>
          <Text style={styles.dayTitle}>День {day.day}</Text>
          {day.meals.map((meal, index) => (
            <View key={day.day + '-' + index} style={styles.mealCard}>
              <View
                style={[
                  styles.mealNumber,
                  index === 1 && styles.mealNumberAccent,
                ]}
              >
                <Text style={styles.mealNumberText}>{index + 1}</Text>
              </View>
              <View style={styles.mealBody}>
                <Text style={styles.mealType}>
                  {mealTypes[meal.meal_type] ?? meal.meal_type}
                </Text>
                <Text style={styles.mealName}>{mealTitle(meal)}</Text>
                <Text style={styles.mealMeta}>
                  {meal.ingredients.length} ингредиента · {meal.cook_time_min}{' '}
                  мин
                </Text>
                <View style={styles.mealIngredients}>
                  {meal.ingredients.map((ingredient, ingredientIndex) => (
                    <Text
                      key={`${ingredient.name}-${ingredientIndex}`}
                      style={styles.mealIngredient}
                    >
                      {ingredientLabel(ingredient)}
                    </Text>
                  ))}
                </View>
              </View>
            </View>
          ))}
        </View>
      ))}
      <View style={styles.budgetCard}>
        <View>
          <Text style={styles.noticeTitle}>
            Бюджет на {plan.days.length} дн.
          </Text>
          <Text style={styles.noticeText}>
            Осталось {Math.max(0, Math.round(budget - plan.totals.cost))} ₽ из{' '}
            {Math.round(budget)} ₽
          </Text>
        </View>
        <Text style={styles.budgetOk}>✓</Text>
      </View>
      {preferred.length > 0 ? (
        <Text style={styles.privacy}>
          Пожелания: {preferred.join(', ')}. Их наличие в меню зависит от
          ограничений и бюджета.
        </Text>
      ) : null}
      <PrimaryButton title="Открыть список покупок" onPress={onOpenShopping} />
    </ScrollView>
  )
}

function ShoppingScreen({
  plan,
  back,
}: {
  plan: PlanResponse
  back: () => void
}) {
  return (
    <ScrollView contentContainerStyle={styles.content}>
      <Header
        step="Список покупок"
        title="Что купить"
        subtitle="Количество учитывает выбранные продукты дома."
      />
      <View style={styles.card}>
        {plan.shopping_list.length === 0 ? (
          <Text style={styles.noticeText}>
            Все нужные продукты уже есть дома.
          </Text>
        ) : (
          plan.shopping_list.map((item) => (
            <View key={item.name} style={styles.productRow}>
              <View style={styles.productText}>
                <Text style={styles.productName}>{item.name}</Text>
                <Text style={styles.productAmount}>
                  {Math.round(item.amount_g)} г
                </Text>
              </View>
              <Text style={styles.productName}>
                {Math.round(item.estimated_cost)} ₽
              </Text>
            </View>
          ))
        )}
      </View>
      <View style={styles.budgetCard}>
        <Text style={styles.noticeTitle}>Итого</Text>
        <Text style={styles.productName}>{Math.round(plan.totals.cost)} ₽</Text>
      </View>
      <PrimaryButton title="Вернуться к плану" onPress={back} />
    </ScrollView>
  )
}

function LoadingScreen() {
  return (
    <View style={styles.stateScreen}>
      <ActivityIndicator color={colors.green} size="large" />
      <Text style={styles.stateTitle}>Составляем рацион…</Text>
      <Text style={styles.stateText}>
        Проверяем ограничения, бюджет и продукты дома
      </Text>
    </View>
  )
}

function ErrorScreen({
  message,
  retry,
  edit,
}: {
  message: string
  retry: () => void
  edit: () => void
}) {
  return (
    <View style={styles.stateScreen}>
      <Text style={styles.errorIcon}>!</Text>
      <Text style={styles.stateTitle}>Не удалось создать план</Text>
      <Text style={styles.stateText}>{message}</Text>
      <PrimaryButton title="Попробовать ещё раз" onPress={retry} />
      <PrimaryButton title="Изменить параметры" onPress={edit} />
    </View>
  )
}

export default function App() {
  const [screen, setScreen] = useState<Screen>(initialScreen)
  const [plan, setPlan] = useState<PlanResponse | null>(null)
  const [error, setError] = useState('Проверьте соединение и повторите запрос')
  const [profileError, setProfileError] = useState('')
  const [pantryError, setPantryError] = useState('')
  const [height, setHeight] = useState('178')
  const [weight, setWeight] = useState('74')
  const [budget, setBudget] = useState('3500')
  const [goal, setGoal] = useState<Goal>('поддержание веса')
  const [maxCookTime, setMaxCookTime] = useState(30)
  const [days, setDays] = useState(1)
  const [products, setProducts] = useState<string[]>([])
  const [catalogLoading, setCatalogLoading] = useState(true)
  const [catalogError, setCatalogError] = useState('')
  const [pantry, setPantry] = useState<Record<string, string>>({})
  const [preferred, setPreferred] = useState<string[]>([])
  const [excluded, setExcluded] = useState<string[]>([])
  const [apiKey, setApiKey] = useState('')
  const [session, setSession] = useState<AuthSession | null>(readSession)
  const [authError, setAuthError] = useState('')
  const [authBusy, setAuthBusy] = useState(false)

  useEffect(() => {
    if (!session) return
    void fetch(apiUrl + '/api/v1/auth/me', {
      headers: { Authorization: `Bearer ${session.access_token}` },
    })
      .then((response) => {
        if (response.status === 401) {
          if (typeof window !== 'undefined')
            window.localStorage.removeItem('meal-planner-session')
          setSession(null)
          setScreen('auth')
        }
      })
      .catch(() => undefined)
  }, [session])

  async function submitAuth(
    mode: 'login' | 'register',
    email: string,
    password: string,
  ) {
    if (password.length < 12 || !email.includes('@')) {
      setAuthError('Введите email и пароль не короче 12 символов')
      return
    }
    setAuthBusy(true)
    setAuthError('')
    try {
      const response = await fetch(apiUrl + '/api/v1/auth/' + mode, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      })
      const body = await response.json()
      if (!response.ok) {
        throw new Error(
          response.status === 409
            ? 'Такой email уже зарегистрирован'
            : response.status === 401
              ? 'Неверный email или пароль'
              : body.message || 'Не удалось войти',
        )
      }
      const nextSession = body as AuthSession
      if (typeof window !== 'undefined')
        window.localStorage.setItem(
          'meal-planner-session',
          JSON.stringify(nextSession),
        )
      setSession(nextSession)
      setApiKey('')
      setPlan(null)
      setScreen('profile')
    } catch (reason) {
      setAuthError(reason instanceof Error ? reason.message : 'Ошибка сети')
    } finally {
      setAuthBusy(false)
    }
  }

  async function signOut() {
    if (session) {
      await fetch(apiUrl + '/api/v1/auth/logout', {
        method: 'POST',
        headers: { Authorization: `Bearer ${session.access_token}` },
      }).catch(() => undefined)
    }
    if (typeof window !== 'undefined')
      window.localStorage.removeItem('meal-planner-session')
    setSession(null)
    setPlan(null)
    setScreen('auth')
  }

  async function openRecentPlan() {
    if (!session) return
    try {
      const response = await fetch(apiUrl + '/api/v1/meal-plans', {
        headers: { Authorization: `Bearer ${session.access_token}` },
      })
      if (!response.ok) throw new Error('Не удалось открыть сохранённые планы')
      const plans = (await response.json()) as PlanResponse[]
      if (!plans.length) throw new Error('У вас пока нет сохранённых планов')
      setPlan(plans[0])
      setScreen('plan')
    } catch (reason) {
      setProfileError(reason instanceof Error ? reason.message : 'Ошибка сети')
    }
  }

  const loadCatalog = useCallback(async () => {
    try {
      const response = await fetch(apiUrl + '/api/v1/products')
      if (!response.ok) throw new Error('Каталог недоступен')
      const names: unknown = await response.json()
      if (
        !Array.isArray(names) ||
        names.length === 0 ||
        !names.every((name) => typeof name === 'string')
      ) {
        throw new Error('Каталог повреждён')
      }
      setProducts(names)
    } catch (reason) {
      setCatalogError(
        reason instanceof Error
          ? reason.message
          : 'Не удалось загрузить каталог',
      )
    } finally {
      setCatalogLoading(false)
    }
  }, [])

  function reloadCatalog() {
    setCatalogLoading(true)
    setCatalogError('')
    void loadCatalog()
  }

  useEffect(() => {
    const timer = setTimeout(() => void loadCatalog(), 0)
    return () => clearTimeout(timer)
  }, [loadCatalog])

  function continueToPantry() {
    const parsedHeight = Number(height)
    const parsedWeight = Number(weight)
    const parsedBudget = Number(budget)
    if (
      !Number.isFinite(parsedHeight) ||
      parsedHeight < 120 ||
      parsedHeight > 230
    ) {
      setProfileError('Рост должен быть от 120 до 230 см')
      return
    }
    if (
      !Number.isFinite(parsedWeight) ||
      parsedWeight < 35 ||
      parsedWeight > 250
    ) {
      setProfileError('Вес должен быть от 35 до 250 кг')
      return
    }
    if (!Number.isFinite(parsedBudget) || parsedBudget <= 0) {
      setProfileError('Укажите бюджет больше нуля')
      return
    }
    setProfileError('')
    setScreen('pantry')
  }

  function togglePantry(name: string) {
    setPantry((current) => {
      const updated = { ...current }
      if (updated[name] === undefined) updated[name] = '100'
      else delete updated[name]
      return updated
    })
    setExcluded((current) => current.filter((item) => item !== name))
  }

  function setPantryAmount(name: string, value: string) {
    setPantry((current) => ({ ...current, [name]: value }))
  }

  function togglePreferred(name: string) {
    setPreferred((current) =>
      current.includes(name)
        ? current.filter((item) => item !== name)
        : [...current, name],
    )
    setExcluded((current) => current.filter((item) => item !== name))
  }

  function toggleExcluded(name: string) {
    const adding = !excluded.includes(name)
    setExcluded((current) =>
      current.includes(name)
        ? current.filter((item) => item !== name)
        : [...current, name],
    )
    if (adding) {
      setPreferred((current) => current.filter((item) => item !== name))
      setPantry((current) => {
        const updated = { ...current }
        delete updated[name]
        return updated
      })
    }
  }

  async function generatePlan() {
    if (products.length === 0) {
      setPantryError('Сначала загрузите каталог продуктов')
      return
    }
    const selectedPantry = Object.entries(pantry).map(([name, value]) => ({
      name,
      amount_g: Number(value),
    }))
    if (
      selectedPantry.some(
        (item) =>
          !Number.isFinite(item.amount_g) ||
          item.amount_g <= 0 ||
          item.amount_g > 10000,
      )
    ) {
      setPantryError('Количество продукта должно быть от 1 до 10 000 г')
      return
    }
    setPantryError('')
    setPlan(null)
    setError('')
    setScreen('loading')
    const controller = new AbortController()
    const timeout = setTimeout(() => controller.abort(), 45000)
    try {
      const response = await fetch(apiUrl + '/api/v1/ai/meal-plans', {
        method: 'POST',
        signal: controller.signal,
        headers: {
          'Content-Type': 'application/json',
          ...(session
            ? { Authorization: `Bearer ${session.access_token}` }
            : apiKey
              ? { 'X-API-Key': apiKey }
              : {}),
        },
        body: JSON.stringify({
          profile: { height_cm: Number(height), weight_kg: Number(weight) },
          goal,
          budget: { amount: Number(budget), currency: 'RUB' },
          days,
          restrictions: excluded.map((item) => 'без ' + item),
          excluded_products: excluded,
          preferred_products: preferred,
          pantry: selectedPantry,
          max_cook_time_min: maxCookTime,
        }),
      })
      if (!response.ok) {
        const failure = await planFailureFromResponse(response)
        if (failure.requestId)
          console.warn('meal_plan_failed', {
            status: response.status,
            requestId: failure.requestId,
          })
        throw new PlanRequestError(failure.message)
      }
      const received: unknown = await response.json().catch(() => null)
      if (
        !received ||
        typeof received !== 'object' ||
        !('days' in received) ||
        !Array.isArray(received.days) ||
        !('shopping_list' in received) ||
        !Array.isArray(received.shopping_list) ||
        !('totals' in received) ||
        !received.totals
      ) {
        throw new PlanRequestError(
          'Сервер вернул неполный план. Попробуйте ещё раз.',
        )
      }
      setPlan(received as PlanResponse)
      setScreen('plan')
    } catch (reason) {
      setPlan(null)
      setError(messageFromPlanException(reason))
      setScreen('error')
    } finally {
      clearTimeout(timeout)
    }
  }

  return (
    <SafeAreaView style={styles.safeArea}>
      <StatusBar style="dark" />
      <View style={styles.phone}>
        {session && screen !== 'auth' ? (
          <Pressable accessibilityRole="button" onPress={() => void signOut()}>
            <Text style={styles.privacy}>
              Выйти из аккаунта {session.email}
            </Text>
          </Pressable>
        ) : null}
        {screen === 'auth' && (
          <AuthScreen
            onSubmit={(mode, email, password) =>
              void submitAuth(mode, email, password)
            }
            onGuest={() => setScreen('profile')}
            error={authError}
            busy={authBusy}
          />
        )}
        {screen === 'profile' && (
          <ProfileScreen
            height={height}
            weight={weight}
            budget={budget}
            goal={goal}
            maxCookTime={maxCookTime}
            days={days}
            apiKey={apiKey}
            accountEmail={session?.email ?? null}
            error={profileError}
            setHeight={setHeight}
            setWeight={setWeight}
            setBudget={setBudget}
            setGoal={setGoal}
            setMaxCookTime={setMaxCookTime}
            setDays={setDays}
            setApiKey={setApiKey}
            openRecent={() => void openRecentPlan()}
            next={continueToPantry}
          />
        )}
        {screen === 'pantry' && (
          <PantryScreen
            products={products}
            catalogLoading={catalogLoading}
            catalogError={catalogError}
            formError={pantryError}
            reloadCatalog={reloadCatalog}
            pantry={pantry}
            preferred={preferred}
            excluded={excluded}
            togglePantry={togglePantry}
            setPantryAmount={setPantryAmount}
            togglePreferred={togglePreferred}
            toggleExcluded={toggleExcluded}
            next={generatePlan}
          />
        )}
        {screen === 'loading' && <LoadingScreen />}
        {screen === 'plan' && plan && (
          <PlanScreen
            plan={plan}
            budget={Number(budget)}
            preferred={preferred}
            onOpenShopping={() => setScreen('shopping')}
          />
        )}
        {screen === 'shopping' && plan && (
          <ShoppingScreen plan={plan} back={() => setScreen('plan')} />
        )}
        {screen === 'error' && (
          <ErrorScreen
            message={error}
            retry={generatePlan}
            edit={() => setScreen('pantry')}
          />
        )}
        {screens.includes(screen as NavigationScreen) && (
          <View style={styles.prototypeNav}>
            {screens.map((item) => (
              <Pressable
                key={item}
                accessibilityRole="button"
                accessibilityLabel={'Открыть экран: ' + item}
                onPress={() =>
                  item !== 'plan' || plan ? setScreen(item) : undefined
                }
                style={styles.navDot}
              >
                <View
                  style={[styles.dot, screen === item && styles.dotActive]}
                />
              </Pressable>
            ))}
          </View>
        )}
      </View>
    </SafeAreaView>
  )
}

const colors = {
  ink: '#172019',
  muted: '#68756b',
  green: '#246b45',
  pale: '#eef5ef',
  line: '#dce5dd',
  cream: '#f7f5ef',
}

const styles = StyleSheet.create({
  safeArea: { flex: 1, backgroundColor: colors.cream },
  phone: {
    flex: 1,
    width: '100%',
    maxWidth: 480,
    alignSelf: 'center',
    backgroundColor: colors.cream,
  },
  content: { padding: 24, paddingBottom: 88 },
  header: { marginTop: 10, marginBottom: 22 },
  brand: {
    color: colors.green,
    fontSize: 12,
    fontWeight: '900',
    letterSpacing: 1.5,
  },
  step: { marginTop: 30, color: colors.green, fontSize: 13, fontWeight: '700' },
  title: {
    marginTop: 8,
    color: colors.ink,
    fontSize: 36,
    fontWeight: '800',
    lineHeight: 40,
  },
  subtitle: {
    marginTop: 12,
    color: colors.muted,
    fontSize: 16,
    lineHeight: 24,
  },
  card: {
    padding: 20,
    borderRadius: 22,
    backgroundColor: '#fff',
    borderWidth: 1,
    borderColor: colors.line,
  },
  sectionTitle: {
    marginBottom: 18,
    color: colors.ink,
    fontSize: 18,
    fontWeight: '800',
  },
  columns: { flexDirection: 'row', gap: 12 },
  field: { flex: 1, marginBottom: 16 },
  label: {
    marginBottom: 8,
    color: colors.muted,
    fontSize: 13,
    fontWeight: '700',
  },
  inputRow: {
    flexDirection: 'row',
    alignItems: 'center',
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: 14,
    backgroundColor: '#fafcf9',
  },
  input: {
    flex: 1,
    padding: 14,
    color: colors.ink,
    fontSize: 16,
    fontWeight: '700',
  },
  suffix: { paddingRight: 14, color: colors.muted, fontSize: 14 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 18 },
  chip: {
    paddingHorizontal: 13,
    paddingVertical: 10,
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: 20,
    backgroundColor: '#fff',
  },
  chipActive: { borderColor: colors.green, backgroundColor: colors.pale },
  chipText: { color: colors.muted, fontSize: 13, fontWeight: '600' },
  chipTextActive: { color: colors.green },
  validationError: {
    marginTop: 4,
    color: '#a63d32',
    fontSize: 13,
    fontWeight: '700',
  },
  button: {
    alignItems: 'center',
    marginTop: 18,
    padding: 17,
    borderRadius: 16,
    backgroundColor: colors.green,
  },
  buttonText: { color: '#fff', fontSize: 16, fontWeight: '800' },
  privacy: {
    marginTop: 13,
    color: colors.muted,
    fontSize: 12,
    textAlign: 'center',
  },
  productRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: 13,
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
  },
  productIcon: {
    alignItems: 'center',
    justifyContent: 'center',
    width: 34,
    height: 34,
    borderRadius: 12,
    backgroundColor: colors.pale,
  },
  productText: { flex: 1, marginLeft: 12 },
  productName: { color: colors.ink, fontSize: 15, fontWeight: '700' },
  productAmount: { marginTop: 3, color: colors.muted, fontSize: 12 },
  amountRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingBottom: 8,
  },
  amountInput: {
    minWidth: 96,
    padding: 8,
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: 8,
    color: colors.ink,
    textAlign: 'right',
  },
  remove: { color: '#9ca69e', fontSize: 24 },
  addProduct: {
    alignItems: 'center',
    marginTop: 16,
    padding: 13,
    borderWidth: 1,
    borderStyle: 'dashed',
    borderColor: colors.green,
    borderRadius: 14,
  },
  addProductText: { color: colors.green, fontSize: 14, fontWeight: '700' },
  notice: {
    marginTop: 14,
    padding: 18,
    borderRadius: 18,
    backgroundColor: colors.pale,
  },
  noticeTitle: { color: colors.ink, fontSize: 14, fontWeight: '800' },
  noticeText: { marginTop: 5, color: colors.muted, fontSize: 13 },
  restrictionChips: { marginTop: 12, marginBottom: 0 },
  summary: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginBottom: 18,
    padding: 18,
    borderRadius: 20,
    backgroundColor: colors.green,
  },
  summaryValue: { color: '#fff', fontSize: 18, fontWeight: '900' },
  summaryLabel: { marginTop: 3, color: '#d9e9df', fontSize: 11 },
  mealCard: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 10,
    padding: 16,
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: 18,
    backgroundColor: '#fff',
  },
  mealNumber: {
    alignItems: 'center',
    justifyContent: 'center',
    width: 38,
    height: 38,
    borderRadius: 14,
    backgroundColor: colors.pale,
  },
  mealNumberAccent: { backgroundColor: '#f4e7c5' },
  mealNumberText: { color: colors.green, fontSize: 14, fontWeight: '900' },
  mealBody: { flex: 1, marginLeft: 13 },
  mealType: {
    color: colors.green,
    fontSize: 11,
    fontWeight: '800',
    textTransform: 'uppercase',
  },
  mealName: {
    marginTop: 3,
    color: colors.ink,
    fontSize: 16,
    fontWeight: '800',
  },
  mealMeta: { marginTop: 5, color: colors.muted, fontSize: 12 },
  mealIngredients: { marginTop: 9, gap: 3 },
  mealIngredient: { color: colors.muted, fontSize: 13 },
  dayTitle: {
    marginVertical: 12,
    color: colors.ink,
    fontSize: 18,
    fontWeight: '800',
  },
  chevron: { color: colors.muted, fontSize: 28 },
  budgetCard: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginTop: 8,
    padding: 18,
    borderRadius: 18,
    backgroundColor: colors.pale,
  },
  budgetOk: { color: colors.green, fontSize: 25, fontWeight: '900' },
  stateScreen: { flex: 1, justifyContent: 'center', padding: 32 },
  stateTitle: {
    marginTop: 22,
    color: colors.ink,
    fontSize: 26,
    fontWeight: '800',
    textAlign: 'center',
  },
  stateText: {
    marginTop: 10,
    color: colors.muted,
    fontSize: 15,
    lineHeight: 23,
    textAlign: 'center',
  },
  errorIcon: {
    alignSelf: 'center',
    width: 52,
    height: 52,
    paddingTop: 7,
    borderRadius: 26,
    backgroundColor: '#f7dfdc',
    color: '#a63d32',
    fontSize: 28,
    fontWeight: '900',
    textAlign: 'center',
  },
  prototypeNav: {
    position: 'absolute',
    right: 0,
    bottom: 18,
    left: 0,
    flexDirection: 'row',
    justifyContent: 'center',
  },
  navDot: { padding: 7 },
  dot: { width: 7, height: 7, borderRadius: 4, backgroundColor: '#bcc8be' },
  dotActive: { width: 22, backgroundColor: colors.green },
})
