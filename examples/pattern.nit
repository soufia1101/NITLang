let status = 2
let message = match status {
    case 0 -> "pending"
    case 1 -> "running"
    case 2 -> "done"
    case _ -> "unknown"
}
print(message)
