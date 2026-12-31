// Small independent app for timing the iOS Simulator and XCTest together.
// Never linked to Mochi. The only interactive control is a native text field.
import UIKit

@main
final class ControlApp: UIResponder, UIApplicationDelegate {
    func application(_ application: UIApplication,
                     configurationForConnecting session: UISceneSession,
                     options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let config = UISceneConfiguration(name:nil, sessionRole:session.role)
        config.delegateClass = ControlScene.self
        return config
    }
}

final class ControlScene: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    func scene(_ scene: UIScene, willConnectTo session: UISceneSession,
               options connectionOptions: UIScene.ConnectionOptions) {
        guard let scene = scene as? UIWindowScene else { return }
        let root = UIViewController()
        let field = UITextField()
        field.accessibilityIdentifier = "control-field"
        field.placeholder = "Medición de referencia"
        field.borderStyle = .roundedRect
        field.translatesAutoresizingMaskIntoConstraints = false
        root.view.backgroundColor = .systemBackground
        root.view.addSubview(field)
        NSLayoutConstraint.activate([
            field.centerXAnchor.constraint(equalTo:root.view.centerXAnchor),
            field.centerYAnchor.constraint(equalTo:root.view.centerYAnchor),
            field.widthAnchor.constraint(equalTo:root.view.widthAnchor, multiplier:0.8)
        ])
        let w = UIWindow(windowScene:scene)
        w.rootViewController = root
        window = w
        w.makeKeyAndVisible()
    }
}
