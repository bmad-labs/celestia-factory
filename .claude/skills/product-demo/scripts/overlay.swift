import AppKit

// Annotation overlay: banner + callouts, each in its own draggable window.
// The user can drag any box; leader lines follow it. Spec: /tmp/cua-callouts.json

struct Point: Decodable {
    let fx: Double
    let fy: Double
    let text: String
    let dir: String?
}

struct Spec: Decodable {
    let banner: String?
    let points: [Point]?
}

final class BoxView: NSView {
    let text: NSAttributedString
    let accent: NSColor
    let radius: CGFloat

    init(text: NSAttributedString, accent: NSColor, radius: CGFloat) {
        self.text = text
        self.accent = accent
        self.radius = radius
        super.init(frame: .zero)
    }

    required init?(coder: NSCoder) { fatalError() }

    override var isFlipped: Bool { true }


    override func draw(_ dirtyRect: NSRect) {
        let path = NSBezierPath(roundedRect: bounds.insetBy(dx: 1, dy: 1),
                                xRadius: radius, yRadius: radius)
        NSColor(calibratedRed: 0.09, green: 0.12, blue: 0.18, alpha: 0.96).setFill()
        path.fill()
        accent.setStroke()
        path.lineWidth = 2
        path.stroke()
        text.draw(at: NSPoint(x: 14, y: 9))
    }
}

func closestPointOn(_ rect: NSRect, to p: NSPoint) -> NSPoint {
    let cx = min(max(p.x, rect.minX), rect.maxX)
    let cy = min(max(p.y, rect.minY), rect.maxY)
    if cx != p.x || cy != p.y { return NSPoint(x: cx, y: cy) }
    let dl = p.x - rect.minX, dr = rect.maxX - p.x
    let dt = p.y - rect.minY, db = rect.maxY - p.y
    let m = min(dl, dr, dt, db)
    if m == dl { return NSPoint(x: rect.minX, y: p.y) }
    if m == dr { return NSPoint(x: rect.maxX, y: p.y) }
    if m == dt { return NSPoint(x: p.x, y: rect.minY) }
    return NSPoint(x: p.x, y: rect.maxY)
}

final class LinesView: NSView {
    var boxes: [() -> (NSRect, NSPoint)] = []

    override func draw(_ dirtyRect: NSRect) {
        let ctx = NSGraphicsContext.current?.cgContext
        ctx?.clear(bounds)
        for box in boxes {
            let (rect, target) = box()
            let anchor = closestPointOn(rect, to: target)
            NSColor(calibratedRed: 1.0, green: 0.80, blue: 0.25, alpha: 0.95).setStroke()
            let line = NSBezierPath()
            line.move(to: anchor)
            line.line(to: target)
            line.lineWidth = 2
            line.stroke()

            NSColor(calibratedRed: 1.0, green: 0.45, blue: 0.25, alpha: 1.0).setFill()
            NSBezierPath(ovalIn: NSRect(x: target.x - 6, y: target.y - 6,
                                        width: 12, height: 12)).fill()
        }
    }
}

final class Callout {
    let window: NSWindow
    let target: NSPoint
    init(window: NSWindow, target: NSPoint) {
        self.window = window
        self.target = target
    }
}

final class OverlayController {
    let screen: NSRect
    let linesWindow: NSWindow
    let linesView = LinesView()
    var callouts: [String: Callout] = [:]
    var banner: (String, NSWindow)?
    var occupied: [NSRect] = []

    init(screen: NSRect) {
        self.screen = screen
        linesWindow = NSWindow(contentRect: screen, styleMask: [.borderless],
                               backing: .buffered, defer: false)
        linesWindow.isOpaque = false
        linesWindow.backgroundColor = .clear
        linesWindow.hasShadow = false
        linesWindow.ignoresMouseEvents = true
        linesWindow.level = .screenSaver
        linesWindow.collectionBehavior = [.canJoinAllSpaces, .stationary, .ignoresCycle]
        linesView.frame = NSRect(origin: .zero, size: screen.size)
        linesWindow.contentView = linesView
        linesWindow.orderFrontRegardless()
        NotificationCenter.default.addObserver(
            forName: NSWindow.didMoveNotification, object: nil, queue: .main
        ) { [weak self] _ in
            self?.rebuildLines()
        }
        NotificationCenter.default.addObserver(
            forName: NSWindow.didResizeNotification, object: nil, queue: .main
        ) { [weak self] _ in
            self?.rebuildLines()
        }
    }

    func apply(_ spec: Spec) {
        applyBanner(spec.banner ?? "")
        let wanted = spec.points ?? []
        let keys = Set(wanted.map { $0.text })
        for (key, callout) in callouts where !keys.contains(key) {
            callout.window.orderOut(nil)
            callouts.removeValue(forKey: key)
        }
        for p in wanted {
            if callouts[p.text] == nil {
                makeCallout(p)
            }
        }
        rebuildLines()
    }

    private func applyBanner(_ text: String) {
        if text.isEmpty {
            banner?.1.orderOut(nil)
            banner = nil
            return
        }
        if let (existing, win) = banner, existing == text { return }
        banner?.1.orderOut(nil)

        let para = NSMutableParagraphStyle()
        para.lineBreakMode = .byWordWrapping
        let str = NSMutableAttributedString(string: text, attributes: [
            .font: NSFont.systemFont(ofSize: 24, weight: .semibold),
            .foregroundColor: NSColor.white,
            .paragraphStyle: para,
        ])
        let maxWidth = screen.width - 60
        let bound = str.boundingRect(with: NSSize(width: maxWidth, height: 400),
                                     options: [.usesLineFragmentOrigin, .usesFontLeading])
        let size = NSSize(width: min(maxWidth, bound.width + 32), height: bound.height + 22)
        let win = makeWindow(size: size)
        let view = BoxView(text: str, accent: NSColor(calibratedRed: 0.35, green: 0.78, blue: 1.0, alpha: 0.95), radius: 10)
        win.contentView = view
        let topLeft = NSPoint(x: 14, y: 14)
        win.setFrameOrigin(toWindowOrigin(topLeft, size: size))
        win.orderFrontRegardless()
        banner = (text, win)
        occupied.append(NSRect(origin: topLeft, size: size))
    }

    private func toWindowOrigin(_ topLeft: NSPoint, size: NSSize) -> NSPoint {
        NSPoint(x: topLeft.x, y: screen.height - topLeft.y - size.height)
    }

    private func makeWindow(size: NSSize) -> NSWindow {
        let win = NSWindow(contentRect: NSRect(origin: .zero, size: size),
                           styleMask: [.borderless], backing: .buffered, defer: false)
        win.isOpaque = false
        win.backgroundColor = .clear
        win.hasShadow = false
        win.level = .screenSaver
        win.collectionBehavior = [.canJoinAllSpaces, .stationary, .ignoresCycle]
        win.isMovableByWindowBackground = true
        win.ignoresMouseEvents = false
        return win
    }

    private func makeCallout(_ p: Point) {
        let str = NSAttributedString(string: p.text, attributes: [
            .font: NSFont.monospacedSystemFont(ofSize: 15, weight: .medium),
            .foregroundColor: NSColor.white,
        ])
        let textSize = str.size()
        let size = NSSize(width: textSize.width + 28, height: textSize.height + 18)
        let target = NSPoint(x: screen.width * p.fx, y: screen.height * p.fy)

        let win = makeWindow(size: size)
        win.contentView = BoxView(text: str,
                                  accent: NSColor(calibratedRed: 1.0, green: 0.80, blue: 0.25, alpha: 0.95),
                                  radius: 8)
        let topLeft = initialOrigin(size: size, target: target, preferLeft: (p.dir ?? "right") == "left")
        win.setFrameOrigin(toWindowOrigin(topLeft, size: size))
        win.orderFrontRegardless()
        callouts[p.text] = Callout(window: win, target: target)
        occupied.append(NSRect(origin: topLeft, size: size))
    }

    private func initialOrigin(size: NSSize, target: NSPoint, preferLeft: Bool) -> NSPoint {
        let sideGap: CGFloat = 26
        let margin: CGFloat = 14
        let gap: CGFloat = 10

        func clamp(_ p: NSPoint) -> NSPoint {
            NSPoint(x: min(max(p.x, margin), screen.width - margin - size.width),
                    y: min(max(p.y, margin), screen.height - margin - size.height))
        }
        func free(_ origin: NSPoint) -> Bool {
            let r = NSRect(origin: origin, size: size).insetBy(dx: -gap, dy: -gap)
            return !occupied.contains { $0.intersects(r) }
        }

        let right = clamp(NSPoint(x: target.x + sideGap, y: target.y - size.height / 2))
        let left = clamp(NSPoint(x: target.x - sideGap - size.width, y: target.y - size.height / 2))
        let above = clamp(NSPoint(x: target.x - size.width / 2, y: target.y - sideGap - size.height))
        let below = clamp(NSPoint(x: target.x - size.width / 2, y: target.y + sideGap))

        let order = preferLeft ? [left, above, below, right] : [right, above, below, left]
        for o in order where free(o) { return o }

        let step = size.height + gap
        let base = preferLeft ? left : right
        for i in 1...12 {
            for sign in [CGFloat(1), CGFloat(-1)] {
                let o = clamp(NSPoint(x: base.x, y: base.y + sign * CGFloat(i) * step))
                if free(o) { return o }
            }
        }
        return right
    }

    func screenRefresh() {
        rebuildLines()
    }

    private func rebuildLines() {
        let screenHeight = screen.height
        linesView.boxes = callouts.values.map { callout in
            { [weak callout] in
                guard let callout = callout else { return (.zero, .zero) }
                let target = NSPoint(x: callout.target.x, y: screenHeight - callout.target.y)
                return (callout.window.frame, target)
            }
        }
        linesView.needsDisplay = true
    }
}

func loadSpec() -> Spec {
    guard
        let data = try? Data(contentsOf: URL(fileURLWithPath: "/tmp/cua-callouts.json")),
        let spec = try? JSONDecoder().decode(Spec.self, from: data)
    else { return Spec(banner: nil, points: []) }
    return spec
}

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
guard let screen = NSScreen.main else { exit(1) }
let controller = OverlayController(screen: screen.frame)
controller.apply(loadSpec())

var last = ""
Timer.scheduledTimer(withTimeInterval: 0.4, repeats: true) { _ in
    let raw = (try? String(contentsOfFile: "/tmp/cua-callouts.json", encoding: .utf8)) ?? ""
    if raw != last {
        last = raw
        controller.apply(loadSpec())
    }
}

Timer.scheduledTimer(withTimeInterval: 0.033, repeats: true) { _ in
    controller.screenRefresh()
}

app.run()
